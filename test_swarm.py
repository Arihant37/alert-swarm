import json
import random
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import swarm
from data import KINDS, dataset, make_alert


def test_tool_agents_catch_their_own_false_alarm():
    owners = {"outside_zone": "zone", "weak_evidence": "evidence", "duplicate": "duplicate"}
    for kind, alert, _ in dataset(140, seed=3):
        for name, agent in swarm.TOOL_AGENTS.items():
            assert agent(alert)["ok"] == (owners.get(kind) != name), (kind, name)


def test_failed_tool_check_skips_debate():
    calls = []

    def llm(system, user):
        calls.append(system)
        return {"ok": True, "reason": "fine"}, 10

    out = swarm.run_swarm(make_alert("outside_zone", random.Random(1)), llm)
    assert not out["send"] and len(calls) == 1
    calls.clear()
    out = swarm.run_swarm(make_alert("real", random.Random(1)), llm)
    assert out["send"] and len(calls) == 3 and out["tokens"] == 30


def test_chat_retries_bad_reply_then_parses(monkeypatch):
    replies = ["not json", 'Sure: {"ok": false, "reason": "x"}']

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"choices": [{"message": {"content": replies.pop(0)}}],
                               "usage": {"total_tokens": 7}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("LLM_MODEL", "fake")
    monkeypatch.setattr(swarm.time, "sleep", lambda s: None)
    try:
        assert swarm.chat("s", "u") == ({"ok": False, "reason": "x"}, 7)
    finally:
        server.shutdown()


def test_every_kind_is_generated():
    assert {k for k, _, _ in dataset(len(KINDS))} == set(KINDS)
