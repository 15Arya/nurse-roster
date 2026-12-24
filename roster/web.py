"""A small local web page for the planner. Only this computer can reach it."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .model import Instance, problems, random_instance, soft_cost
from .repair import repair
from .search import build

PAGE = Path(__file__).with_name("page.html")


def answer(path, o):
    if path == "/api/random":
        inst = random_instance(int(o["nurses"]), int(o["days"]), int(o["seed"]), float(o["tightness"]))
        inst.validate()
        return {"inst": inst.to_json()}
    inst = Instance.from_json(o["inst"])
    if path == "/api/build":
        r = build(inst, 3)
        return {"roster": r, "cost": r and soft_cost(inst, r)}
    if path == "/api/check":
        return {"problems": problems(inst, o["roster"])}
    if path == "/api/repair":
        if problems(inst, o["roster"]):
            raise ValueError("fix the broken rules in this roster first")
        got = repair(inst, o["roster"], int(o["nurse"]), [int(d) for d in o["days"]], 4)
        got["inst"] = got["inst"].to_json()
        got["cost"] = got["roster"] and soft_cost(inst, got["roster"])
        return got
    if path == "/api/explain":
        try:
            from .explain import explain
        except ImportError:
            raise ValueError("explanations need OR-Tools: pip install ortools")
        return explain(inst, 3)
    raise ValueError("unknown request")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.reply(200, PAGE.read_bytes(), "text/html")
        else:
            self.reply(404, b"{}")

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > 1_000_000:
                raise ValueError("request too large")
            self.reply(200, json.dumps(answer(self.path, json.loads(self.rfile.read(size)))).encode())
        except (ValueError, KeyError, TypeError, IndexError) as e:
            self.reply(400, json.dumps({"error": str(e) or "bad request"}).encode())

    def log_message(self, *args):
        pass


def serve(port=8080):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Open http://127.0.0.1:{port}   (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
