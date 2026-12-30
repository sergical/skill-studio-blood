"""Asks the built program for skills of skills.sh, and holds its answers against a server made here.

Usage: find.py PROGRAM [--real]. It works in temporary homes. The server listens on 127.0.0.1 and writes down each request whole, so that a check sees all that leaves the Mac. One case waits the 15 seconds after which an answer is given up.
With --real it does another part instead: three requests to Skill Studio's real server and one to skills.sh, with everyday words, and no home of a person. Beside each check stands what to change in the program when it fails.
"""
import http.server, json, os, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

PROGRAM = os.path.abspath(sys.argv[1])
wrong, asked = [], []


def case(what, ok, seen=""):
    print("ok    " if ok else "WRONG ", what)
    if not ok: wrong.append(what); print("       ", str(seen)[:1500])


def row(name, source, installs=5, kind="github"): return {"id": f"{source}/{name}", "slug": name, "name": name, "source": source, "installs": installs, "sourceType": kind, "installUrl": f"https://github.com/{source}", "url": f"https://www.skills.sh/{source}/{name}"}
ROWS = [row("pdf", "acme/papers", 1234567), row("pdf", "other/tools", 990), row("~tax", "acme/kit", 1), row("plan;rm -rf ~", "acme/odd"), row("charts", "docs.example.org", 7, "well-known"), row("$(id)", "acme/odd"), row("last", "acme/kit"), row("guide", "docs.example.org", 7, "well-known"), row("sheet", "docs.example.org", 7, "well-known")]
# Each of these is left out: a name that steers a terminal, one with a second line, two that turn the text around, an option, a path, a name that is no text, and a source with a second line.
HIDDEN = [row("a\x1b[2Jb", "acme/kit"), row("a\n  pdf, from acme/papers", "acme/kit"), row("a\u202efdp", "acme/kit"), row("a\u061cb", "acme/kit"), row("--trust", "acme/kit"), row("../up", "acme/kit"), row(7, "acme/kit"), row("ok", "acme/kit\nok")]
# These are shown, and no command is offered for them: `add` would take none of the sources, or for another one.
NO_REPO = [row("x", s) for s in ("http://example.org/a", "file:///etc", "acme/kit/deep", "acme/kit@main", "-x/kit", "ext::sh -c id")]


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append((self.path, dict(self.headers)))
        kind = self.path.split("q=")[-1]; text = json.dumps({"data": ROWS}); status, more = 200, {}
        if kind == "hidden": text = json.dumps({"data": HIDDEN + ROWS[:1]})
        if kind == "norepo": text = json.dumps({"data": NO_REPO})
        if kind == "nothing": text = json.dumps({"data": []})
        if kind == "broken": text = '{"data": [{"name": "pd'
        if kind == "deep": text = "[" * 500_000
        if kind == "empty": text = ""
        if kind == "page": text = "<html>Sign in to the hotel's network</html>"
        if kind == "often": status, text, more = 429, '{"error":"Too many requests"}', {"Retry-After": "60"}
        if kind == "paused": status, text = 503, '{"error":"Skill browsing is temporarily paused"}'
        if kind == "x": status, text = 400, '{"error":"invalid_query","message":"Query must be at least 2 characters."}'
        if kind == "moved": status, text, more = 302, "", {"Location": f"http://127.0.0.1:{self.server.server_port}/stolen"}
        if kind == "late": time.sleep(17)
        self.send_response(status)
        for k, v in more.items(): self.send_header(k, v)
        if kind == "moved": self.send_header("Content-Length", "0")
        self.end_headers()
        try:
            if kind == "huge":
                for _ in range(300): self.wfile.write(b" " * 100_000)
            self.wfile.write(text.encode())
        except OSError: pass
    def log_message(self, *_): pass


def serve():
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server); s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s.server_port


def run(home, *args, **more): return subprocess.run([PROGRAM, *args], cwd=home, env={"HOME": str(home), "PATH": "/usr/bin:/bin", "TMPDIR": str(BASE), **more}, capture_output=True, text=True, timeout=60)
def files(home): return {str(p.relative_to(home)): p.read_bytes() if p.is_file() else None for p in home.rglob("*")}


def a_home():
    """One with pdf from acme/papers, a skill from a repo that looks private, one by hand, one from a web site, one from a git repo at the same host, and settings of curl that would send a cookie and a login."""
    home = Path(tempfile.mkdtemp(dir=BASE)).resolve(); (home / ".claude").mkdir()
    for name in ("pdf", "secret-payroll", "last", "charts", "guide", "sheet"):
        folder = home / ".agents/skills" / name; folder.mkdir(parents=True); (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: About {name}.\n---\nUse {name}.\n")
    (home / ".agents/.skill-lock.json").write_text(json.dumps({"version": 3, "dismissed": {}, "skills": {n: {"source": s, "sourceType": "github", "sourceUrl": f"https://github.com/{s}.git", "skillPath": f"skills/{n}/SKILL.md"} for n, s in (("pdf", "acme/papers"), ("secret-payroll", "hushcorp/internal"), ("sheet", "acme/kit"))} | {
        # As `npx skills` 1.13 writes them.
        "charts": {"source": "docs.example.org", "sourceType": "well-known", "sourceUrl": "https://docs.example.org/.well-known/skills/charts/SKILL.md", "sourceBaseUrl": "https://docs.example.org", "skillFolderHash": ""},
        "guide": {"source": "https://docs.example.org/kit.git", "sourceType": "git", "sourceUrl": "https://docs.example.org/kit.git", "skillPath": "skills/guide/SKILL.md"}}}))
    (home / ".curlrc").write_text('cookie = "who=me"\nheader = "X-Mine: hushcorp"\nuser-agent = "hushcorp"\nlocation\nnetrc\n'); (home / ".netrc").write_text("machine 127.0.0.1 login me password hushcorp\n")
    return home


def with_the_stand_in():
    port, home = serve(), a_home(); at = {"SKILL_STUDIO_SERVER": f"http://127.0.0.1:{port}"}
    def ask(*args, **more): done = run(home, "find", *args, "--json", **{**at, **more}); return json.loads(done.stdout)
    was = files(home); a, text = ask("tax & forms?", "é"), run(home, "find", "pdf", **at).stdout; every = ask("--limit", "3"); has = {(k["name"], k["source"]): k for k in a["data"]["skills"]}
    # When these fail: `find` or `listed` in core/store, or app/find.blood.
    case("words, the most installed ones and --limit ask for what they say", [p for p, _ in asked] == ["/api/v1/skills/search?limit=10&q=tax%20%26%20forms%3F%20%C3%A9", "/api/v1/skills/search?limit=10&q=pdf", "/api/v1/skills?view=all-time&page=0&per_page=3"], [p for p, _ in asked])
    case("the skills come in the order of the server, and no more than asked for", [(k["name"], k["source"], k["installs"]) for k in a["data"]["skills"]] == [(r["name"], r["source"], r["installs"]) for r in ROWS] and a["data"]["words"] == "tax & forms? é" and len(every["data"]["skills"]) == 3 and "pdf, from acme/papers, 1,234,567 installs" in text, [a, text])
    case("a skill here is known by its record, also of a web site, one of another source is told apart, and one by hand or at the same host is not known", [[t["same_source"] for t in has[k]["here"]] for k in (("pdf", "acme/papers"), ("pdf", "other/tools"), ("last", "acme/kit"), ("~tax", "acme/kit"), ("charts", "docs.example.org"), ("guide", "docs.example.org"), ("sheet", "docs.example.org"))] == [[True], [False], [None], [], [True], [None], [False]], a["data"])
    case("the commands read the first three that are not here from that source, and a web site has none", [n["args"] for n in a["next"]] == [["add", s, n, "--preview"] for n, s in (("pdf", "other/tools"), ("~tax", "acme/kit"), ("plan;rm -rf ~", "acme/odd"))] and has[("charts", "docs.example.org")]["address"] is None and "cannot add it" in text, a["next"])
    # When this fails: `disk.typed`, or an answer that does not go through it.
    lines = [subprocess.run(["/bin/zsh", "-fc", "print -rN -- " + l.split(": skill-studio ")[1]], env={"HOME": str(home)}, cwd=home, capture_output=True, text=True).stdout.split("\0")[:-1] for l in text.splitlines() if l.startswith("To read") and "SOURCE" not in l]; case("in zsh each command is that one and no other", lines == [n["args"] for n in a["next"]], lines)
    # When this fails: the words for curl in core/store. It must be true of every request in this file.
    a = ask("hidden"); case("a row that could steer the terminal, fake a line, or pass for an option or a path is left out and counted", ([k["name"] for k in a["data"]["skills"]], a["data"]["left_out"]) == (["pdf"], len(HIDDEN)), a["data"])
    a = ask("norepo"); case("a source that add would not take has no address and no command", [k["address"] for k in a["data"]["skills"]] == [None] * len(NO_REPO) and not a["next"], a)
    a = ask("nothing"); case("no skill for the words is an answer", a["end"] == "Done" and a["data"]["skills"] == [], a)

    # When these fail: `find`, `refusal` or `listed` in core/store.
    says = {"broken": "not a list of skills", "deep": "not a list of skills", "empty": "not a list of skills", "page": "not a list of skills", "huge": "larger than any list", "late": "no answer within 15 seconds", "often": "too many requests for now. Try again in 60 seconds.", "paused": "Skill browsing is temporarily paused. Try again", "x": "at least 2 characters.", "moved": "another address"}
    for word, part in says.items():
        t = time.time(); done = run(home, "find", word, **at); case(f"{word}: one sentence says why", done.returncode == 1 and not done.stdout and done.stderr.startswith("skills.sh could not be asked. ") and part in done.stderr and done.stderr.count("\n") == 1 and time.time() - t < 17, [done, time.time() - t])
    off = run(home, "find", "pdf", SKILL_STUDIO_SERVER="http://127.0.0.1:9"); plain = run(home, "find", "pdf", SKILL_STUDIO_SERVER="http://example.org"); case("without a network, or with an address without encryption, it says that too", off.returncode == plain.returncode == 1 and "Is this Mac online?" in off.stderr and "example.org" not in str(asked), [off, plain])
    logins = [run(home, "find", "pdf", SKILL_STUDIO_SERVER=s) for s in (f"http://127.0.0.1:{port}@example.org", f"https://me:hushcorp@127.0.0.1:{port}", f"http://me@127.0.0.1:{port}")]; case("an address of a server with a login in it is not asked, and the login not repeated", all(r.returncode == 1 and "hold no login" in r.stderr and "hushcorp" not in r.stderr for r in logins), logins)
    many = run(home, "find", "--limit", "101"); case("more than 100 is a wrong use", many.returncode == 2 and "at most 100" in many.stderr, many)

    # The server here is the proxy too: it is asked for the whole address of another one.
    asked_before = len(asked); a = ask("pdf", SKILL_STUDIO_SERVER="http://127.0.0.1:9", http_proxy=f"http://127.0.0.1:{port}"); case("a proxy that the shell names is used", a["end"] == "Done" and [p for p, _ in asked[asked_before:]] == ["http://127.0.0.1:9/api/v1/skills/search?limit=10&q=pdf"], [a, asked[asked_before:]])
    own = [{k: v for k, v in h.items() if k not in ("Host", "Accept", "Proxy-Connection")} for _, h in asked]
    case(f"none of {len(asked)} requests holds a name from this home, a cookie, a login or a setting of the person, and none went to where a redirect led", all(h == {"User-Agent": "skill-studio", "DNT": "1"} for h in own) and not any(x in str(asked) for x in ("payroll", "hushcorp", "acme", "stolen", str(home))), own)
    # When this fails: `find` in app/app.blood writes, or lets another part do it.
    case("no file of the home is another one", files(home) == was, set(files(home)) ^ set(was))


def with_the_real_one():
    home = Path(tempfile.mkdtemp(dir=BASE)).resolve(); got = json.loads(run(home, "find", "pdf", "--json").stdout); top = json.loads(run(home, "find", "--json").stdout); none = run(home, "find", "a")
    site = json.loads(urllib.request.urlopen(urllib.request.Request("https://skills.sh/api/search?q=pdf&limit=10", headers={"User-Agent": "skill-studio"}), timeout=20).read())
    names = [(k["name"], k["source"]) for k in got["data"]["skills"]]; case("the first ten for pdf are those of the site's own search", len(names) == 10 and names == [(k["name"], k["source"]) for k in site["skills"]], [names, site])
    counts = [k["installs"] for k in top["data"]["skills"]]; case("the ten most installed ones have their installs and an address", len(counts) == 10 and min(counts) > 100_000 and all(k["address"] for k in top["data"]["skills"]), top)
    case("a single letter is refused in the words of skills.sh", none.returncode == 1 and "2 characters" in none.stderr, none)


with tempfile.TemporaryDirectory() as BASE:
    if "--real" in sys.argv: with_the_real_one()
    else: with_the_stand_in()

print(f"{len(wrong)} wrong")
sys.exit(1 if wrong else 0)
