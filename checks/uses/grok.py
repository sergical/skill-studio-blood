"""Asks the real Grok Build: a session uses the skill `pdf` and names `off`, which is switched off, then a fork of that session uses it too. Two uses, though the fork's log holds both.

Usage: grok.py PROGRAM GROK. Which Grok Build to take and where it is, checks/agents/e2e.py says: 0.1.220 cannot fork.
Grok Build gets no account. A server in this file stands in for the model, and calls the tool that the prompt asks for. Everything happens in a temporary home.
It exits with 1 when a count is wrong; then the shape of the logs has changed, and `grok_line` or `grok_logs` in core/uses must follow.
"""
import json, os, re, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

program, grok = [os.path.abspath(p) for p in sys.argv[1:3]]

class Model(BaseHTTPRequestHandler):
    def log_message(self, *_): pass
    def answer(self, kind, body):
        self.send_response(200); self.send_header("content-type", kind); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.answer("application/json", b'{"object":"list","data":[]}')
    def do_POST(self):
        body = b""
        if self.headers.get("transfer-encoding", "").lower() == "chunked":
            while size := int(self.rfile.readline(), 16): body += self.rfile.read(size); self.rfile.readline()
            self.rfile.readline()
        else: body = self.rfile.read(int(self.headers["content-length"]))
        asked = json.loads(body)
        messages = asked.get("messages", [])
        last = max((n for n, m in enumerate(messages) if m["role"] == "user"), default=0)
        file = re.search(r"READ (/\S+?/SKILL\.md)", json.dumps(messages[last:last + 1]))
        said, why = {"role": "assistant", "content": "done"}, "stop"
        if file and asked.get("tools") and not any(m["role"] == "tool" for m in messages[last:]):
            said, why = {"role": "assistant", "tool_calls": [{"index": 0, "id": f"call_{last}", "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"target_file": file[1]})}}]}, "tool_calls"
        parts = [{"choices": [{"index": 0, "delta": said, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": why}]}, {"choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}]
        self.answer("text/event-stream", b"".join(b"data: " + json.dumps({"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "m", **p}).encode() + b"\n\n" for p in parts) + b"data: [DONE]\n\n")

server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
threading.Thread(target=server.serve_forever, daemon=True).start()
wrong = 0
def case(what, ok, seen):
    global wrong
    wrong += not ok
    print("ok    " if ok else "WRONG ", what, "" if ok else f"\n        {str(seen)[:1500]}", flush=True)

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
    root = os.path.realpath(place)
    for variable in (None, "GROK_HOME"):
        home = f"{root}/{variable or 'usual'}"
        file = home + "/.agents/skills/pdf/SKILL.md"
        for name in ("off", "pdf"):
            os.makedirs(f"{home}/.agents/skills/{name}")
            with open(f"{home}/.agents/skills/{name}/SKILL.md", "w") as f: f.write(f"---\nname: {name}\ndescription: A sample.\n---\nUse pdftotext.\n")
        os.makedirs(home + "/shop"); os.makedirs(home + "/tmp")
        own = home + ("/else/grok" if variable else "/.grok")
        os.makedirs(own)
        with open(own + "/config.toml", "w") as f: f.write(f'[cli]\nauto_update = false\n[models]\ndefault = "m"\n[model.m]\nmodel = "m"\nname = "m"\nbase_url = "http://127.0.0.1:{server.server_port}"\napi_key = "x"\n[skills]\ndisabled = ["off"]\n')
        env = {"HOME": home, "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", **({variable: own} if variable else {})}
        def ask(*args):
            r = subprocess.run([grok, *args, "--output-format", "json", "--always-approve"], cwd=home + "/shop", stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
                env={**env, "TMPDIR": home + "/tmp", "XAI_API_KEY": "x", "GROK_MODELS_BASE_URL": f"http://127.0.0.1:{server.server_port}", "GROK_TELEMETRY_TRACE_UPLOAD": "0", "GROK_FOLDER_TRUST": "0"})
            try: return json.loads(r.stdout)["sessionId"]
            except (ValueError, KeyError): sys.exit(f"Grok Build gave no session: {r.stdout[-800:]} {r.stderr[-800:]}")
        def used():
            data = json.loads(subprocess.run([program, "uses", "--days", "all", "--json"], cwd=home, env=env, capture_output=True, text=True, check=True).stdout)["data"]
            return {s["name"]: tuple(s["used"][k] for k in ("sessions", "typed", "called", "read")) for s in data["skills"] if s["used"] and s["used"]["sessions"]}
        where = variable or "the usual folder"
        first = ask("-p", "/pdf a.pdf /off b")
        case(f"{where}: typed in one session, and the skill that is off is not counted", used() == {"pdf": (1, 1, 0, 0)}, used())
        ask("--resume", first, "--fork-session", "-p", "hello")
        case(f"{where}: a fork that does not use it adds nothing", used() == {"pdf": (1, 1, 0, 0)}, used())
        ask("--resume", first, "--fork-session", "-p", "READ " + file)
        case(f"{where}: a fork that reads it is the second use, not the third", used() == {"pdf": (2, 1, 0, 1)}, used())
sys.exit(1 if wrong else 0)
