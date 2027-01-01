"""After window/run.sh build, run python3 window/checks/acts.py with Accessibility access.
Each button on the page of a skill is pressed in the real app. The files then equal those that the command makes in a second home.
"""
import http.server, json, os, shutil, socket, subprocess, tempfile, threading, time
from pathlib import Path

from setup import opened, program

CLEAN = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}


def text_of(name, more=""): return f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n{more}"
def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)


def git(at, *args):
    return subprocess.run(["git", "-C", str(at), "-c", "user.name=a", "-c", "user.email=a@example.org", *args], env={"HOME": str(at), **CLEAN}, check=True, capture_output=True, text=True).stdout.strip()


def home_at(home, address, first):
    """Two skills from dotagents, one of them edited, one with a fault in its header and one made by hand."""
    lists, locks = "version = 1\n", "version = 1\n"
    for name in ("plain", "edited"):
        lists += f'\n[[skills]]\nname = "{name}"\nsource = "acme/pack"\n'
        locks += f'\n[skills.{name}]\nsource = "acme/pack"\nresolved_url = "{address}"\nresolved_path = "skills/{name}"\nresolved_commit = "{first}"\n'
        write(home / f".agents/skills/{name}/SKILL.md", text_of(name) + ("Mine.\n" if name == "edited" else ""))
    write(home / ".agents/agents.toml", lists); write(home / ".agents/agents.lock", locks)
    write(home / ".agents/skills/broken/SKILL.md", "---\nname: broken\ndescription: Use when: a colon breaks it\n---\nText.\n")
    write(home / ".agents/skills/byhand/SKILL.md", text_of("byhand"))
    # pi refuses that header, and Codex reads it.
    for folder in (".codex", ".pi/agent"): (home / folder).mkdir(parents=True)
    subprocess.run([program, "agents", "settings", "off"], cwd=home, env={"HOME": str(home), **CLEAN}, check=True, capture_output=True)
    return home


def files(home):
    """All that agents and installers read, with one name for both homes."""
    return {str(p.relative_to(home)): (p.read_bytes().replace(str(home).encode(), b"~"), p.stat().st_mode) for folder in (".agents", ".codex", ".pi") for p in (home / folder).rglob("*") if p.is_file() and "skill-studio-blood" not in str(p)}


class Store(http.server.BaseHTTPRequestHandler):
    """Stands in for Skill Studio's server, which asks skills.sh."""
    asked = []
    def do_GET(self):
        self.asked.append(self.path); self.send_response(200); self.end_headers()
        self.wfile.write(json.dumps({"data": [{"name": n, "source": s, "installs": 1234, "sourceType": k} for n, s, k in (("fresh", "acme/pack", "github"), ("charts", "docs.example.org", "well-known"))]}).encode())
    def log_message(self, *_): pass


def check(base):
    pack = base / "pack"
    for n in ("plain", "edited"): write(pack / f"skills/{n}/SKILL.md", text_of(n))
    git(pack, "init", "-q", "-b", "main"); git(pack, "config", "uploadpack.allowFilter", "true"); git(pack, "add", "-A"); git(pack, "commit", "-qm", "x"); first = git(pack, "rev-parse", "HEAD")
    for n in ("plain", "edited"): write(pack / f"skills/{n}/SKILL.md", text_of(n, "Newer.\n"))
    for n in ("fresh", "second"): write(pack / f"skills/{n}/SKILL.md", text_of(n))
    git(pack, "add", "-A"); git(pack, "commit", "-qm", "y")
    with socket.create_server(("127.0.0.1", 0)) as s: port = s.getsockname()[1]
    daemon = subprocess.Popen(["git", "daemon", "--listen=127.0.0.1", f"--port={port}", f"--base-path={base}", "--export-all", "--reuseaddr"], env=CLEAN, stderr=subprocess.DEVNULL)
    try:
        address = f"git://127.0.0.1:{port}/pack"
        one, two = home_at(base / "one", address, first), home_at(base / "two", address, first)

        ruler = base / "ruler"; write(ruler / "SKILL.md", text_of("ruler")); write(ruler / "run.py", "import zlib\nexec(zlib.decompress(DATA))\n")
        for home in (one, two): write(home / ".gitconfig", f'[url "git://127.0.0.1:{port}/"]\n\tinsteadOf = https://github.com/acme/\n')

        store = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Store); threading.Thread(target=store.serve_forever, daemon=True).start()
        write(one / ".zprofile", f"export SKILL_STUDIO_SERVER=http://127.0.0.1:{store.server_port}\n")

        def same(*command, text=None):
            # 4 is for a change that left something as it was, such as an update of a source with a skill that was edited here.
            ran = subprocess.run([program, *command], cwd=two, env={"HOME": str(two), "PATH": CLEAN["PATH"]}, capture_output=True, text=True, input=text); assert ran.returncode in (0, 4), ran.stdout
            until = time.monotonic() + 20
            while files(one) != files(two) and time.monotonic() < until: time.sleep(0.1)
            now, want = files(one), files(two)
            assert now == want, {k: (now.get(k), want.get(k)) for k in {*now, *want} if now.get(k) != want.get(k)}
            print("The window did the same as", " ".join(command))

        with opened(one) as (wait, use):
            def press(label, opens=""):
                """A button works once the page is loaded, and in the sheet once the program has told what it would do.
                Of a press that opens a sheet macOS says that it failed, so then the sheet itself tells."""
                until = time.monotonic() + 8
                while True:
                    try: use("button", label); break
                    except AssertionError:
                        if opens and "AXSheet" in wait(""): break
                        if time.monotonic() > until: raise
                        time.sleep(0.1)
                if opens: wait(opens)

            wait("Skills, 4")
            # With real keys, from Home to a skill, and to a sheet.
            use("find", "plain"); wait("Global · ~/.agents/skills/plain"); use("find", "settings"); wait("Manage Repos…"); press("Cancel"); print("Cmd+K led to a skill and to Settings")
            use("shelf", "Skills")
            use("open", "broken"); wait("Mend…"); press("Mend…", "Mend broken?"); press("Mend"); same("fix", "broken")
            use("open", "plain"); wait("Update…"); press("Update…", "+ Newer."); press("Update"); same("update", "plain")
            wait("Updated")
            # The program refuses to write over an edit, and the sheet has its way out.
            use("open", "edited"); wait("Global · ~/.agents/skills/edited"); press("Update…", "Close")
            press("Close")
            # What comes after the preview was not read, so it stays.
            press("Back to the Original…", "given up"); late = one / ".agents/skills/edited/late.txt"; late.write_text("late\n"); press("Take the Original"); wait("Look at the preview again"); late.unlink()
            assert files(one) == files(two)
            press("Keep as My Own…", "is yours"); press("Keep as My Own"); same("own", "edited")
            before = files(one)
            use("open", "byhand"); wait("Global · ~/.agents/skills/byhand", gone="Update…"); press("Remove…", "would take away"); press("Remove"); same("remove", "byhand")
            wait("Removed")
            def undone(what):
                use("menu", "Undo"); until = time.monotonic() + 20
                while files(one) != before and time.monotonic() < until: time.sleep(0.1)
                now = files(one); assert now == before, {k for k in {*now, *before} if now.get(k) != before.get(k)}
                subprocess.run([program, "undo"], cwd=two, env={"HOME": str(two), **CLEAN}, check=True, capture_output=True)
                print("One Undo took back", what, "byte for byte.")

            undone("the removal"); wait("byhand")
            # Three rows together: one switch, one command, one Undo.
            use("pick", "broken", "byhand", "plain"); wait("3 skills"); use("choose", "All agents", "Off"); same("set", "broken", "byhand", "plain", "off"); undone("a switch of three skills")
            wait("3 skills"); (one / "Documents").mkdir(); press("Export…", "New folder:"); press("Export"); wait("Exported 3 skills")
            pack = one / "Documents/Skills"; subprocess.run([program, "export", two / "Skills", "broken", "byhand", "plain"], cwd=two, env={"HOME": str(two), **CLEAN}, check=True, capture_output=True)
            held = lambda at: {str(p.relative_to(at)): p.read_bytes() for p in at.rglob("*") if p.is_file()}
            assert held(pack) and held(pack) == held(two / "Skills"), held(pack)
            print("The window did the same as export")
            press("Remove…", "Remove 3 skills?"); press("Remove"); same("remove", "broken", "byhand", "plain"); undone("a removal of three skills")
            # Where from, which ones, and what they hold.
            use("menu", "Add Skills…"); wait("A repo on GitHub"); use("type", "Source", "acme/pack"); press("Continue", "Skills of acme/pack"); wait("fresh")
            use("toggle", "fresh"); use("toggle", "second"); press("Continue", "You have no skill from acme/pack yet"); press("Trust and Add 2 Skills")
            same("add", "acme/pack", "fresh", "second", "--trust"); wait("2 skills"); undone("two added skills")
            # A folder on this Mac is told whole too, with what a script in it may hide.
            use("menu", "Add Skills…"); wait("A repo on GitHub"); use("type", "Source", str(ruler)); press("Continue", "Add ruler?"); told = wait("Use ruler.")
            assert "A script may hide the code it runs" in told and "run.py" in told, told
            press("Trust and Add"); same("add", str(ruler)); undone("an added folder")
            # One that skills.sh has: what is typed as a source never goes out, words only by that button, and the skill is read before it is added.
            use("menu", "Add Skills…"); wait("A repo on GitHub"); (one / "payroll").mkdir(); use("type", "Source", "payroll"); press("Continue"); wait("payroll", gone="Reading the source"); (one / "payroll").rmdir()
            use("choose", "Where from", "Search skills.sh"); use("type", "Words", ".NET paint"); assert not Store.asked, Store.asked; press("Search", "On skills.sh for .NET paint"); wait("Not in a repo on GitHub")
            press("Read fresh from acme/pack"); wait("Use fresh."); press("Trust and Add"); same("add", "acme/pack", "fresh", "--trust"); undone("a skill found on skills.sh"); assert len(Store.asked) == 1 and "q=.NET%20paint" in Store.asked[0], Store.asked
            # A text that the person has. One without a header is refused in the sheet, and what they typed stays there.
            use("menu", "Add Skills…"); wait("A repo on GitHub"); use("choose", "Where from", "Paste a Text"); use("type", "Text of the skill", "Just words."); press("Add", "it has no header"); assert files(one) == before
            mine = text_of("pasted", "Mine, with ümläuts.\n"); use("type", "Text of the skill", "\n" + mine); press("Add"); same("new", "pasted", text=mine); undone("a pasted skill")
            # All that a source brought, together.
            write(base / "pack/skills/plain/SKILL.md", text_of("plain", "Newest.\n")); git(base / "pack", "commit", "-qam", "z")
            # The skill that is the person's own is from there too, by another record, and stays out of it.
            told = json.loads(subprocess.run([program, "sources", "--json"], cwd=two, env={"HOME": str(two), **CLEAN}, check=True, capture_output=True).stdout); its = next(s["id"] for s in told["data"]["sources"] if s["installer"] == "dotagents")
            use("shelf", "Sources"); wait("Every folder"); press("Look Now"); wait("Sources, 2 newer")
            press("Update…", "Update acme/pack?"); wait("+ Newest."); press("Update"); same("update", its); wait("Sources, 1 newer"); undone("an update of a source"); wait("Sources, 2 newer")
            press("Remove…", "Remove acme/pack?"); wait("would take away"); press("Remove"); same("remove", its); undone("a removal of a source")
    finally: daemon.terminate(); daemon.wait()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as base: check(Path(base).resolve())
