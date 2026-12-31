"""Run checks/restore.py PROGRAM with skills 1.13 and dotagents 3.5 on PATH.
Real installers and Git. Git can only fetch the disposable repositories here.
"""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

PROGRAM = Path(sys.argv[1]).resolve()
GIT = shutil.which("git")
count = 0


def check(label, condition, detail):
    global count
    assert condition, (label, detail)
    count += 1
    print("ok", label, flush=True)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def files(folder):
    return {str(p.relative_to(folder)): (p.lstat().st_mode, os.readlink(p) if p.is_symlink() else p.read_bytes())
            for p in folder.rglob("*") if ".git" not in p.parts and (p.is_symlink() or p.is_file())}


def run(folder, *args):
    return subprocess.run(args, cwd=folder, env=env, text=True, capture_output=True,
                          stdin=subprocess.DEVNULL, timeout=150)


def start(folder, *args):
    result = run(folder, *args)
    if result.returncode:
        raise AssertionError(result)
    return result.stdout.strip()


def ask(*args, at=None):
    result = run(at or project / "src", PROGRAM, *args, "--json")
    data = json.loads(result.stdout)
    assert (result.returncode, data["end"]) in [(0, "Done"), (1, "Failed")], result
    return data


def commit(names, version):
    for name in names:
        folder = source / "skills" / name
        write(folder / "SKILL.md", f"---\nname: {name}\ndescription: Use {name}.\n---\nRevision {version}.\n")
        write(folder / "run.sh", f"echo {version}\n")
        (folder / "run.sh").chmod(0o755)
    start(source, GIT, "add", ".")
    start(source, GIT, "-c", "user.name=Example", "-c", "user.email=a@example.org", "commit", "-qm", "skills")
    return start(source, GIT, "rev-parse", "HEAD")


def for_claude():
    # Only Claude Code is installed on this Mac. Its project folder needs a link.
    folder = base / "team"
    folder.mkdir()
    start(folder, GIT, "init", "-qb", "main")
    (home / ".claude").mkdir()
    start(folder, "skills", "add", "acme/kit", "-s", "pdf", "-a", "universal", "claude-code", "-y")
    write(folder / "mine/skills/notes/SKILL.md", "---\nname: notes\ndescription: Keep notes.\n---\nLocal.\n")
    start(folder, "skills", "add", "./mine", "-s", "notes", "-a", "universal", "-y")
    shared = folder / ".agents/skills"
    link = folder / ".claude/skills/pdf"
    link.unlink()

    def claude_state():
        listed = ask("list", "--here", at=folder)
        return {k["name"]: e["state"] for k in listed["data"]["skills"]
                for e in k["each"] if e["agent"] == "claude"}

    # A shared copy may have been installed for another agent. Only an explicit
    # add should link it to Claude. The suggested command must really work.
    before = files(folder)
    gap = ask("apply", "--here", at=folder)
    check("restore offers to link the existing skill without changing it",
          gap["end"] == "Done" and not gap["undo"] and files(folder) == before
          and [n["args"] for n in gap["next"]] == [["add", str(shared / "pdf"), "--here"]], gap)
    give = ask(*gap["next"][0]["args"], at=folder)
    check("the suggested link makes the existing skill available",
          give["end"] == "Done" and claude_state()["pdf"] == "auto", give)
    back = ask("undo", give["undo"], at=folder)
    check("Undo of the link preserves every original file", back["end"] == "Done" and files(folder) == before, back)

    # Project locks can also record websites, downloads and package skills.
    # Use their lock fields without accessing a website or installing packages.
    lock = folder / "skills-lock.json"
    info = json.loads(lock.read_text())
    other = {"guide": ("well-known", "example.org"), "forms": ("download", "https://example.org/forms.zip"),
             "helper": ("node_modules", "@example/kit")}
    for name, (kind, source) in other.items():
        row = {"sourceType": kind, "source": source, "computedHash": info["skills"]["notes"]["computedHash"]}
        if kind == "well-known":
            row["sourceUrl"] = "https://example.org"
        if kind == "download":
            row["sourceUrl"] = source
        if kind == "node_modules":
            row["skillPath"] = "skills/helper/SKILL.md"
        info["skills"][name] = row
    write(lock, json.dumps(info))
    shutil.rmtree(shared / "pdf")
    before = files(folder)
    # On failure stage only Git rows and plan agent links in the same change.
    dry = ask("apply", "--here", "--preview", at=folder)
    check("preview names non-Git sources and includes the missing Claude link",
          dry["end"] == "Done" and dry["data"]["skipped_local"] == ["notes"]
          and {r["name"]: r["kind"] for r in dry["data"]["skipped_sources"]} == {n: v[0] for n, v in other.items()}
          and [(r["name"], r["links"]) for r in dry["data"]["restores"]] == [("pdf", [str(link)])]
          and files(folder) == before, dry)
    made = ask("apply", "--here", "--trust", at=folder)
    check("Claude loads the restored Git sibling of the skipped skills",
          made["end"] == "Done" and made["data"]["restores"] == dry["data"]["restores"]
          and link.resolve() == shared / "pdf" and claude_state()["pdf"] == "auto", made)
    past = ask("history", at=folder)["data"]["changes"][0]
    check("the restore in history identifies its project", past["id"] == made["undo"]
          and past["asked"] == f"apply --here, in {folder}", past)
    off = ask("set", "pdf", "off", "--here", at=folder)
    check("Claude sees the restored skill as off in the repo",
          off["end"] == "Done" and claude_state()["pdf"] == "off", off)
    on = ask("undo", off["undo"], at=folder)
    check("Undo makes it available to Claude again", on["end"] == "Done" and claude_state()["pdf"] == "auto", on)
    back = ask("undo", made["undo"], at=folder)
    check("one Undo removes the restored skill and its link only",
          back["end"] == "Done" and files(folder) == before, back)
    # Skipped siblings must not make a broken Git record acceptable.
    original = lock.read_text()
    broken = json.loads(original)
    del broken["skills"]["pdf"]["computedHash"]
    write(lock, json.dumps(broken))
    no = ask("apply", "--here", "--trust", at=folder)
    check("a malformed Git row still stops restore", no["end"] == "Failed" and not link.exists(), no)
    write(lock, original)
    # With both tools, the same Claude directory must not also get individual links.
    shutil.rmtree(folder / ".claude")
    shutil.rmtree(folder / ".agents")
    write(folder / "agents.toml", 'version = 1\nagents = ["claude"]\n[[skills]]\nname = "map"\nsource = "acme/kit"\n')
    before = files(folder)
    made = ask("apply", "--here", "--trust", at=folder)
    check("a mixed restore uses a single directory link for Claude",
          made["end"] == "Done" and link.parent.is_symlink() and link.resolve() == shared / "pdf"
          and (link.parent / "map").resolve() == shared / "map"
          and all(r["links"] == [str(link.parent)] for r in made["data"]["restores"]), made)
    restored = files(folder)
    back = ask("undo", made["undo"], at=folder)
    check("one Undo removes both skills and their shared link", back["end"] == "Done" and files(folder) == before, back)
    redo = ask("redo", made["undo"], at=folder)
    check("Redo gives Claude both skills through the same directory link",
          redo["end"] == "Done" and files(folder) == restored and claude_state() == {"pdf": "auto", "map": "auto"}, redo)


def packages():
    folder = base / "packages"
    folder.mkdir()
    start(folder, GIT, "init", "-qb", "main")
    package = "@example/guide"
    dep = folder / "node_modules" / package
    shared = folder / ".agents/skills"
    lock = folder / "skills-lock.json"
    write(folder / "package.json", json.dumps({"dependencies": {package: "1.0.0"}, "skills": ["acme/kit"]}))
    write(dep / "package.json", json.dumps({"name": package, "version": "1.0.0"}))
    shutil.copytree(source / "skills/map", dep / "skills/map")
    before = files(folder)
    # On failure isolate sync from remote declarations and require trust for the package.
    dry = ask("apply", "--here", "--preview", at=folder)
    no = ask("apply", "--here", at=folder)
    check("preview finds only the bundled skill and its package needs trust",
          dry["end"] == "Done" and [(x["name"], x["source"]) for x in dry["data"]["restores"]] == [("map", package)]
          and no["end"] == "Failed" and files(folder) == before, (dry, no))
    made = ask("apply", "--here", "--trust", at=folder)
    check("a first sync installs a copy and records its package",
          made["end"] == "Done" and not (shared / "map").is_symlink()
          and files(shared / "map") == files(dep / "skills/map")
          and json.loads(lock.read_text())["skills"]["map"]["sourceType"] == "node_modules", made)
    back = ask("undo", made["undo"], at=folder)
    check("Undo removes the new npm lock and all copies", back["end"] == "Done" and files(folder) == before, back)

    # Start with the real tools' records. Add a new package skill alongside a locked one.
    start(folder, "skills", "sync", "--no-frozen-lockfile", "--no-remote", "--copy", "-a", "universal", "-y")
    start(folder, "skills", "add", "acme/kit", "-s", "pdf", "-a", "universal", "-y")
    old = json.loads(lock.read_text())["skills"]
    shutil.rmtree(shared)
    shutil.copytree(source / "skills/atlas", dep / "skills/atlas")
    before = files(folder)
    # On failure reconcile by package, path and hash and append only missing lock rows.
    made = ask("apply", "--here", "--trust", at=folder)
    rows = json.loads(lock.read_text())["skills"]
    check("one restore brings back Git and npm skills and adds only the new npm row",
          made["end"] == "Done" and {x["name"] for x in made["data"]["restores"]} == {"pdf", "map", "atlas"}
          and all(files(shared / name) == files(source / "skills" / name) for name in ["pdf", "map", "atlas"])
          and rows.pop("atlas")["source"] == package and rows == old, made)
    again = ask("apply", "--here", at=folder)
    check("a repeat leaves the installed packages alone", again["end"] == "Done" and not again["undo"], again)
    back = ask("undo", made["undo"], at=folder)
    check("one Undo leaves both original lock rows intact", back["end"] == "Done" and files(folder) == before, back)
    shutil.copytree(dep / "skills/map", shared / "map")
    write(shared / "map/run.sh", "keep my edits\n")
    edited = files(folder)
    no = ask("apply", "--here", "--trust", at=folder)
    check("an edited package skill stops the whole restore", no["end"] == "Failed" and files(folder) == edited, no)
    shutil.rmtree(shared / "map")
    write(dep / "skills/map/run.sh", "changed since sync\n")
    before = files(folder)
    # On failure skip the row whose package moved on, and leave its record as it is.
    made = ask("apply", "--here", "--trust", at=folder)
    check("a changed package is skipped with its record kept, and the skills beside it return",
          made["end"] == "Done" and {x["name"] for x in made["data"]["restores"]} == {"pdf", "atlas"}
          and [x["name"] for x in made["data"]["skipped_sources"]] == ["map"] and not (shared / "map").exists()
          and json.loads(lock.read_text())["skills"]["map"] == old["map"] and "Adds atlas to skills-lock.json" in made["said"], made)
    ask("undo", made["undo"], at=folder)

    # The person's own skill has the name of one that a package also ships, and no record has either.
    write(shared / "atlas/SKILL.md", "---\nname: atlas\ndescription: Mine.\n---\n")
    mine = files(shared / "atlas")
    made = ask("apply", "--here", "--trust", at=folder)
    check("a person's own skill keeps its name and does not stop the restore",
          made["end"] == "Done" and [x["name"] for x in made["data"]["restores"]] == ["pdf"] and files(shared / "atlas") == mine, made)
    ask("undo", made["undo"], at=folder)

    # Without --copy sync links into node_modules, and the links stay when the dependencies are removed.
    shutil.rmtree(shared / "atlas")
    lock.write_text(json.dumps({"version": 2, "skills": old}))
    (shared / "map").symlink_to("../../node_modules/@example/guide/skills/map")
    write(folder / "agents.toml", 'version = 1\n\n[[skills]]\nname = "atlas"\nsource = "path:custom/atlas"\n')
    # The package is one of an npm workspace: itself a link, to its folder in the repo.
    dep.rename(folder / "guide")
    dep.symlink_to("../../guide")
    made = ask("apply", "--here", "--trust", at=folder)
    check("an updated package behind a link is skipped, and one leaves the name of the repo's own skill alone",
          made["end"] == "Done" and [x["name"] for x in made["data"]["restores"]] == ["pdf"]
          and [x["name"] for x in made["data"]["skipped_sources"]] == ["map"] and "differs from skills-lock.json" in made["said"]
          and (shared / "map").is_symlink() and not (shared / "atlas").exists(), made)
    ask("undo", made["undo"], at=folder)
    (folder / "agents.toml").unlink()
    dep.unlink()
    (folder / "guide").rename(dep)
    os.rename(folder / "node_modules", folder.parent / "removed")
    made = ask("apply", "--here", "--trust", at=folder)
    check("a link to a package that is gone does not stop the Git skills, and stays",
          made["end"] == "Done" and [x["name"] for x in made["data"]["restores"]] == ["pdf"]
          and [x["name"] for x in made["data"]["skipped_sources"]] == ["map"] and "is not installed" in made["said"]
          and (shared / "map").is_symlink(), made)
    ask("undo", made["undo"], at=folder)
    os.rename(folder.parent / "removed", folder / "node_modules")
    (shared / "map").unlink()

    # As in a worktree that borrows the dependencies of the main checkout: sync cannot run, Git skills still return.
    os.rename(folder / "node_modules", folder.parent / "borrowed")
    (folder / "node_modules").symlink_to(folder.parent / "borrowed")
    made = ask("apply", "--here", "--trust", at=folder)
    check("npm packages that cannot be read do not stop the Git skills",
          made["end"] == "Done" and [x["name"] for x in made["data"]["restores"]] == ["pdf"]
          and "Did not look for skills in npm packages" in made["said"], made)


def copies(agent, directory):
    folder = base / agent
    folder.mkdir()
    start(folder, GIT, "init", "-qb", "main")
    start(folder, "skills", "add", "acme/kit", "-s", "atlas", "map", "--copy", "-a", agent, "-y")
    existing, shared = folder / directory, folder / ".agents/skills"
    shutil.rmtree(existing / "map")
    # If either fails, check all the installer's real copies, including agent-only installs.
    before = files(folder)
    restored = ask("apply", "--here", "--trust", at=folder)
    check(f"an unchanged {agent} copy stays while its missing sibling returns",
          restored["end"] == "Done" and [r["name"] for r in restored["data"]["restores"]] == ["map"]
          and files(shared / "map") == files(source / "skills/map") and not (shared / "atlas").exists()
          and files(existing / "atlas") == files(source / "skills/atlas"), restored)
    back = ask("undo", restored["undo"], at=folder)
    check(f"Undo leaves the original {agent} copy alone", back["end"] == "Done" and files(folder) == before, back)
    shutil.copytree(existing / "atlas", shared / "atlas")
    write(existing / "atlas/run.sh", "edited\n")
    before = files(folder)
    no = ask("apply", "--here", "--trust", at=folder)
    check(f"an edited {agent} copy blocks restore even with an unchanged shared copy",
          no["end"] == "Failed" and not no["undo"] and files(folder) == before, no)


def declarations():
    folder = base / "declared"
    folder.mkdir()
    start(folder, GIT, "init", "-qb", "main")
    shutil.copytree(source / "skills/atlas", folder / "custom/atlas")
    write(folder / "local/notes/SKILL.md", "---\nname: notes\ndescription: Keep notes.\n---\nMy notes.\n")
    config = folder / "agents.toml"
    write(config, '''version = 1
agents = ["claude"]
[[skills]]
name = "atlas"
source = "path:custom/atlas"
[[skills]]
name = "*"
source = "path:local"
[[skills]]
name = "*"
source = "acme/kit"
exclude = ["pdf", "notes"]
[[skills]]
name = "custom-name"
source = "acme/kit"
path = "skills/pdf"
''')
    start(folder, "dotagents", "--project", "install")
    shared = folder / ".agents/skills"
    original = files(folder)
    for name in ["map", "custom-name"]:
        shutil.rmtree(shared / name)
    # On failure separate the declared destination from the source path and name.
    before = files(folder)
    dry = ask("apply", "--here", "--preview", at=folder)
    check("local sources stay local and explicit names still override a Git wildcard",
          dry["end"] == "Done" and {(r["name"], r["header"]) for r in dry["data"]["restores"]}
          == {("map", "map"), ("custom-name", "pdf")} and files(folder) == before, dry)
    made = ask("apply", "--here", "--trust", at=folder)
    check("restoring an alias alongside a local skill reproduces the install",
          made["end"] == "Done" and files(folder) == original, made)
    back = ask("undo", made["undo"], at=folder)
    check("Undo preserves local skills, links and records", back["end"] == "Done" and files(folder) == before, back)
    # On failure check for collisions by the name agents read as well as the folder.
    shutil.copytree(source / "skills/pdf", shared / "another")
    before = files(folder)
    no = ask("apply", "--here", "--trust", at=folder)
    check("an alias cannot hide a duplicate header", no["end"] == "Failed" and files(folder) == before, no)


def restore():
    seed = base / "seed"
    for path in [project, source, seed]:
        path.mkdir()
        start(path, GIT, "init", "-qb", "main")
    (project / "src").mkdir()
    first = commit(["pdf", "map", "atlas"], 1)
    # The wrapper routes both GitHub spellings to a local Git repo. It also
    # records where each fetch ran, and can make an edit during a fetch.
    (base / "kit.git").symlink_to(source)
    config = base / "gitconfig"
    write(config, f'[url "{source.as_uri()}"]\n    insteadOf = https://github.com/acme/kit\n')
    trace = base / "trace"
    wrapper = base / "bin/git"
    write(wrapper, f"""#!/bin/sh
echo "$HOME $PWD $*" >> {shlex.quote(str(trace))}
if test -f {base}/edit; then
  mv {base}/edit {project}/skills-lock.json
fi
export GIT_CONFIG_GLOBAL={shlex.quote(str(config))} GIT_ALLOW_PROTOCOL=file
exec {shlex.quote(GIT)} "$@"
""")
    wrapper.chmod(0o755)
    for agent, directory in (("claude-code", ".claude/skills"), ("eve", "agent/skills"), ("astrbot", "data/skills")):
        copies(agent, directory)
    declarations()
    start(seed, "skills", "add", "acme/kit", "-s", "pdf", "-a", "universal", "-y")
    config_text = '''version = 1
agents = ["claude"]
[[skills]]
name = "*"
source = "acme/kit"
exclude = ["pdf"]
'''
    write(seed / "agents.toml", config_text)
    start(seed, "dotagents", "--project", "install")
    lock = project / "skills-lock.json"
    dot = project / "agents.lock"
    shared = project / ".agents/skills"
    for file in [lock, dot, project / "agents.toml"]:
        shutil.copy(seed / file.name, file)
    write(project / ".claude/settings.json", '{"hooks":{"Stop":[{"hooks":[{"type":"command","command":"echo mine"}]}]}}\n')
    write(project / ".mcp.json", '{"mcpServers":{"mine":{"command":"mine"}}}\n')
    write(project / ".agents/.gitignore", "# keep this\n/skills/atlas\n")
    shutil.copytree(seed / ".agents/skills/atlas", shared / "atlas")
    # Refuse a new directory link exposing skills outside this dotagents install.
    before = files(project)
    no = ask("apply", "--here", "--trust")
    check("a new directory link cannot share unrelated skills", no["end"] == "Failed" and files(project) == before, no)
    (project / ".claude/skills").symlink_to("../.agents/skills")
    original = files(project)
    second = commit(["map", "atlas"], 2)
    trace.write_text("")
    # If these fail, correct the source checks and the CLI's isolated environment.
    plain = ask("apply")
    check("plain apply never runs an installer", plain["end"] == "Done" and files(project) == original and not trace.read_text(), plain)
    dry = ask("apply", "--here", "--preview")
    check("preview from below the root names only the two missing skills",
          dry["end"] == "Done" and {r["name"] for r in dry["data"]["restores"]} == {"pdf", "map"}
          and not dry["undo"] and files(project) == original, dry)
    check("both installers fetch in disposable homes and projects",
          all(f"/{tool}-home " in trace.read_text() and f"/{tool} " in trace.read_text()
              for tool in ["skills", "dotagents"]) and str(project) not in trace.read_text(), trace.read_text())
    no = ask("apply", "--here")
    check("the repo's records do not grant trust", no["end"] == "Failed" and not no["undo"] and files(project) == original, no)
    # On failure check staged folder selection, directory links, lock fields and ignore lines.
    result = ask("apply", "--here", "--trust")
    check("one change restores both skills, with their executable scripts",
          result["end"] == "Done" and result["undo"] and files(shared / "pdf") == files(seed / ".agents/skills/pdf")
          and files(shared / "map") == files(source / "skills/map")
          and (project / ".claude/skills/map").resolve() == shared / "map", result)
    after = files(project)
    changed = {p for p in original.keys() | after.keys() if original.get(p) != after.get(p)}
    check("no hooks, MCP, other skills or unrelated records changed",
          changed == {"agents.lock", ".agents/.gitignore"} |
          {f".agents/skills/{name}/{file}" for name in ["pdf", "map"] for file in ["SKILL.md", "run.sh"]}
          and first in dot.read_text().split("[skills.atlas]")[1].split("[skills.map]")[0]
          and second in dot.read_text().split("[skills.map]")[1].split("[skills.atlas]")[0], changed)
    again = ask("apply", "--here")
    check("a repeat has nothing to undo", again["end"] == "Done" and not again["undo"] and files(project) == after, again)
    # On failure check the edit's before/after prints and the granularity of the record edits.
    script = shared / "pdf/run.sh"
    script.write_text("keep my edit\n")
    modified = files(project)
    no = ask("undo", result["undo"])
    check("Undo refuses a later edit without removing a sibling", no["end"] == "Failed" and files(project) == modified, no)
    no = ask("apply", "--here", "--trust")
    check("an edited locked skill is refused", no["end"] == "Failed" and files(project) == modified, no)
    shutil.copy(seed / ".agents/skills/pdf/run.sh", script)
    back = ask("undo", result["undo"])
    check("one Undo returns every file and link", back["end"] == "Done" and files(project) == original, back)
    edited = shared / "atlas/run.sh"
    edited.write_text("mine\n")
    before = files(project)
    no = ask("apply", "--here", "--trust")
    check("an edited installed skill blocks the whole restore", no["end"] == "Failed" and files(project) == before, no)
    shutil.copy(seed / ".agents/skills/atlas/run.sh", edited)
    # On failure compare the live inputs again after the fetch and before beginning the change.
    write(base / "edit", lock.read_text() + "\n")
    no = ask("apply", "--here", "--trust")
    check("a save during the fetch survives and blocks the restore",
          no["end"] == "Failed" and not no["undo"] and not (shared / "pdf").exists()
          and lock.read_bytes() == (seed / lock.name).read_bytes() + b"\n", no)
    # On failure gate every address before either installer starts.
    record = json.loads(lock.read_text())
    record["skills"]["pdf"]["sourceUrl"] = "https://reported-source.example/kit"
    write(lock, json.dumps(record))
    trace.write_text("")
    no = ask("apply", "--here", "--trust")
    check("trust cannot fetch a reported address", no.get("error") == "reported_source" and not trace.read_text(), no)
    # Most repos share only the dotagents list. Check creation and removal of the lock.
    lock.unlink()
    dot.unlink()
    shutil.rmtree(project / ".agents")
    shutil.rmtree(project / ".claude")
    # A dotagents source policy still applies even when we trust the repo.
    write(project / "agents.toml", config_text + "\n[trust]\n")
    no = ask("apply", "--here", "--trust")
    check("trust does not override dotagents policy", no["end"] == "Failed" and not dot.exists() and not shared.exists(), no)
    write(project / "agents.toml", config_text)
    before = files(project)
    made = ask("apply", "--here", "--trust")
    check("a shared declaration works without agents.lock", made["end"] == "Done" and second in dot.read_text()
          and (project / ".claude/skills/map").resolve() == shared / "map", made)
    # A real install must recognize the link. Run on a copy so its own writes
    # cannot affect the checks on Undo below.
    again = base / "again"
    shutil.copytree(project, again, symlinks=True)
    rerun = run(again, "dotagents", "--project", "install")
    check("the next dotagents install uses the restored directory link",
          rerun.returncode == 0 and os.readlink(project / ".claude/skills") == "../.agents/skills"
          and (again / ".claude/skills/map").resolve() == again / ".agents/skills/map", rerun)
    prior = dot.read_text()
    write(dot, prior + '\n[skills.other]\nsource = "acme/kit"\n')
    added = files(project)
    no = ask("undo", made["undo"])
    check("Undo keeps a new lock that another install used", no["end"] == "Failed" and files(project) == added, no)
    write(dot, prior)
    shutil.copytree(source / "skills/pdf", shared / "pdf")
    added = files(project)
    no = ask("undo", made["undo"])
    check("Undo cannot hide a skill added since restore", no["end"] == "Failed" and files(project) == added, no)
    shutil.rmtree(shared / "pdf")
    back = ask("undo", made["undo"])
    check("Undo removes a lock it created", back["end"] == "Done" and files(project) == before, back)
    # Refuse before creating the directory link if the folder has gained another skill.
    shutil.copytree(source / "skills/pdf", shared / "pdf")
    added = files(project)
    dry = ask("redo", made["undo"], "--preview")
    no = ask("redo", made["undo"])
    check("Redo cannot share a skill added since Undo",
          dry["end"] == no["end"] == "Failed" and files(project) == added, no)
    shutil.rmtree(shared / "pdf")
    redo = ask("redo", made["undo"])
    check("Redo restores both siblings from the change", redo["end"] == "Done" and (shared / "map").exists()
          and (shared / "atlas").exists() and second in dot.read_text(), redo)
    # On a fresh clone a checked-in link can be dangling until the shared skills arrive.
    ask("undo", made["undo"])
    for folder in [project / ".agents", project / ".claude"]:
        if folder.exists():
            shutil.rmtree(folder)
    (project / ".claude").mkdir()
    (project / ".claude/skills").symlink_to("../.agents/skills")
    linked = ask("apply", "--here", "--trust")
    check("an existing directory link works again without rewriting it",
          linked["end"] == "Done" and (project / ".claude/skills/map").resolve() == shared / "map"
          and os.readlink(project / ".claude/skills") == "../.agents/skills", linked)
    for_claude()
    packages()


with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    home, project, source = base / "home", base / "project", base / "kit"
    home.mkdir()
    env = {"HOME": str(home), "PATH": f"{base}/bin:{os.environ['PATH']}", "TMPDIR": str(base),
           "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_ALLOW_PROTOCOL": "file", "DISABLE_TELEMETRY": "1", "CI": "1"}
    restore()
    print(count, "passed")
