"""Stands in for the model: saves each request under <folder>/<first part of its path>/ and answers 400, so nothing goes on."""
import gzip, itertools, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

out, count = Path(sys.argv[1]), itertools.count()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def answer(self, code, body):
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self): self.answer(200, b'{"data":[],"models":[],"object":"list"}')

    def do_POST(self):
        if self.headers.get("transfer-encoding", "").lower() == "chunked":
            body = b""
            while size := int(self.rfile.readline().split(b";")[0], 16):
                body += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
        if self.headers.get("content-encoding") == "gzip": body = gzip.decompress(body)
        folder = out / self.path.strip("/").split("/")[0]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{next(count):05d}.json").write_bytes(body)
        self.answer(400, b'{"type":"error","error":{"type":"invalid_request_error","message":"recorded"}}')


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
(out / "port").write_text(str(server.server_port))
server.serve_forever()
