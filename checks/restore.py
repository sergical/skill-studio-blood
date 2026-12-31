"""Run checks/restore.py PROGRAM with skills 1.8.1 or 1.13 and dotagents 3.5 on PATH.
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


def ask(*args):
    result = run(project / "src", PROGRAM, *args, "--json")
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
    # On failure check staged folder selection, per-skill links, lock fields and ignore lines.
    result = ask("apply", "--here", "--trust")
    check("one change restores both skills, with their executable scripts",
          result["end"] == "Done" and result["undo"] and files(shared / "pdf") == files(seed / ".agents/skills/pdf")
          and files(shared / "map") == files(source / "skills/map")
          and (project / ".claude/skills/map").resolve() == shared / "map", result)
    after = files(project)
    changed = {p for p in original.keys() | after.keys() if original.get(p) != after.get(p)}
    check("no hooks, MCP, other skills or unrelated records changed",
          changed == {"agents.lock", ".agents/.gitignore", ".claude/skills/map"} |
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
    prior = dot.read_text()
    write(dot, prior + '\n[skills.other]\nsource = "acme/kit"\n')
    added = files(project)
    no = ask("undo", made["undo"])
    check("Undo keeps a new lock that another install used", no["end"] == "Failed" and files(project) == added, no)
    write(dot, prior)
    back = ask("undo", made["undo"])
    check("Undo removes a lock it created", back["end"] == "Done" and files(project) == before, back)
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


with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    home, project, source = base / "home", base / "project", base / "kit"
    home.mkdir()
    env = {"HOME": str(home), "PATH": f"{base}/bin:{os.environ['PATH']}", "TMPDIR": str(base),
           "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_ALLOW_PROTOCOL": "file", "DISABLE_TELEMETRY": "1", "CI": "1"}
    restore()
    print(count, "passed")
