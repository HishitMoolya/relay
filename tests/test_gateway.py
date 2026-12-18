"""Run a real Relay client against a loopback FreeLLMAPI protocol fixture."""
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from connect_freellmapi import save_key
from relay.agent import Agent
from relay.config import Config
from relay.server import handle, state


class GatewayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.trace = []
        self.status = 200
        self.answers = []
        test = self

        class Fixture(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_GET(self):
                test.trace.append((self.path,self.headers.get("Authorization"),None))
                self.reply(200,{"data":[
                    {"id":"auto"},{"id":"fusion"},{"id":"auto:writing","available":True},
                    {"id":"alpha","available":True,"execution_status":"ready","supported_parameters":["tools"]},
                    {"id":"beta","execution_status":"ready","supported_parameters":["temperature"]},
                    {"id":"blocked","execution_status":"exhausted"},
                    {"id":"missing","execution_status":"needsKey"}]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.trace.append((self.path,self.headers.get("Authorization"),body))
                if self.path.startswith("/v1/") and test.status!=200:
                    self.reply(test.status,{"error":"sensitive-upstream-detail"})
                    return
                msg = test.answers.pop(0) if test.answers else {"content":"All done"}
                self.reply(200,{"choices":[{"message":msg}],"usage":{"total_tokens":120}})

            def reply(self,status,body):
                self.send_response(status)
                self.send_header("X-Routed-Via","test-provider/alpha")
                self.send_header("X-Fallback-Attempts","1")
                self.send_header("X-Fallback-Trail","sensitive-upstream-detail")
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

        server = ThreadingHTTPServer(("127.0.0.1",0),Fixture)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.cfg = Config(self.root)
        host = f"http://127.0.0.1:{server.server_port}"
        self.cfg.base = host+"/local"
        self.cfg.key = ""
        self.cfg.gateway_base = host+"/v1"
        self.cfg.gateway_key = "fake-unified-key"
        self.a = Agent(self.cfg)
        self.addCleanup(self.a.db.conn.close)

    def settle(self,chat):
        for _ in range(300):
            if chat not in self.a.busy:
                return state(self.a,chat)
            time.sleep(.01)
        self.fail("Relay worker did not finish")

    def send(self,model="",chat=""):
        result = handle(self.a,"chat",dict(chat=chat,text="Test",model=model))
        return self.settle(result["chat"])

    def test_default_stays_local(self):
        self.send()
        self.assertEqual(len(self.trace),1)
        self.assertEqual(self.trace[0][:2],("/local/chat/completions",None))

    def test_catalog_and_cache(self):
        rows = handle(self.a,"models",{})["models"]
        self.assertEqual([r["id"] for r in rows],["auto:writing","alpha","beta"])
        self.assertFalse(rows[-1]["tools"])
        self.a.gateway.select("alpha")
        with self.assertRaises(ValueError):
            self.a.gateway.select("blocked")
        self.assertEqual(len(self.trace),1)
        self.assertEqual(self.trace[0][:2],("/v1/models?execution_status=ready","Bearer fake-unified-key"))
        self.assertFalse(any("key" in k for r in rows for k in r))

    def test_chat_mode(self):
        d = self.send("beta")
        self.assertNotIn("tools",self.trace[-1][2])
        self.assertEqual(d["history"][-1]["content"],"All done")
        with self.assertRaises(ValueError):
            self.send("auto",d["chat"])
        self.send(chat=d["chat"])
        self.assertEqual(self.trace[-1][2]["model"],"beta")
        self.assertNotIn("routing",str(self.trace[-1][2]["messages"]))

    def test_approved_call_continues_on_same_route(self):
        self.answers = [{"tool_calls":[{"id":"c1","function":{"name":"task","arguments":'{"text":"one"}'}}]}]
        d = self.send("auto:fast")
        self.assertFalse(d["tasks"])
        handle(self.a,"review",dict(chat=d["chat"],id=d["pending"]["id"],allow=True))
        result = self.settle(d["chat"])
        self.assertEqual(len(result["tasks"]),1)
        self.assertEqual([t[2]["model"] for t in self.trace],["auto:fast","auto:fast"])
        self.assertEqual(self.trace[-1][2]["messages"][-1]["tool_call_id"],"c1")
        self.assertIn("tools",self.trace[0][2])
        self.assertIn("test-provider/alpha",json.dumps(result))
        self.assertIn("120 tokens",json.dumps(result))
        self.assertNotIn("fake-unified-key",json.dumps(result))
        self.assertNotIn("sensitive-upstream-detail",json.dumps(result))

    def test_no_tools_from_text_model(self):
        self.answers = [{"tool_calls":[{"function":{"name":"tasks","arguments":"{}"}}]}]
        d = self.send("beta")
        self.assertIn("Blocked",d["history"][-1]["content"])
        self.assertFalse(d["audit"])

    def test_transient_failover(self):
        self.cfg.gateway_fallback = True
        self.status = 429
        d = self.send("auto:reliable")
        self.assertEqual(len(self.trace),2)
        self.assertEqual(self.trace[-1][:2],("/local/chat/completions",None))
        self.assertEqual(d["history"][-1]["content"],"All done")

    def test_auth_error_no_retry(self):
        self.cfg.gateway_fallback = True
        self.status = 401
        d = self.send("auto")
        self.assertEqual(len(self.trace),1)
        self.assertIn("unified key",d["history"][-1]["content"])
        self.assertNotIn("sensitive-upstream-detail",json.dumps(d))

    def test_no_key_no_call(self):
        self.cfg.gateway_key = ""
        with self.assertRaises(ValueError):
            self.send("auto:smart")
        self.assertFalse(self.trace)

    def test_helper(self):
        path = self.root/".env"
        path.write_text("EXAMPLE=preserved\nFREELLMAPI_KEY=old\n")
        save_key(self.root,"FREELLMAPI_KEY","new")
        self.assertEqual(path.read_text(),"EXAMPLE=preserved\nFREELLMAPI_KEY=new\n")
        with self.assertRaises(ValueError):
            save_key(self.root,"FREELLMAPI_KEY","x\nOTHER=y")
