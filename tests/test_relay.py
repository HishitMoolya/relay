import json
import os
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from relay.config import Config, endpoint
from relay.agent import Agent
from relay.server import Handler, state


class RelayTests(unittest.TestCase):
    def setUp(self):
        # Preserve OS networking and TLS variables (notably SystemRoot on Windows).
        keys = ("GITHUB_TOKEN", "BRAVE_API_KEY", "GOOGLE_ACCESS_TOKEN", "GOOGLE_CLIENT_ID",
                "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
        env = patch.dict(os.environ, {})
        env.start()
        for key in (*keys,"TEST_KEY"):
            os.environ.pop(key,None)
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.c = Config(self.root)
        self.a = Agent(self.c)
        self.db = self.a.db
        self.addCleanup(self.db.conn.close)

    def idle(self, chat):
        for i in range(300):
            if chat not in self.a.busy:
                return self.db.history(chat)[-1]["content"]
            time.sleep(.01)
        self.fail("Worker timed out")

    def run_text(self, text):
        chat = self.a.start("",text)
        self.idle(chat)
        return chat

    def review(self, chat, allow=True):
        pending = self.db.pending(chat)
        self.assertIsNotNone(pending)
        decision = dict(allow=allow,id=pending["id"])
        self.a.start(chat, decision=decision)
        self.idle(chat)
        return decision

    def test_approval_once(self):
        chat = self.run_text("/task demo")
        self.assertEqual(self.db.items("task"),[])
        with self.assertRaises(ValueError):
            self.a.start(chat,"/tasks")
        decision = self.review(chat)
        self.assertEqual(self.db.items("task")[0]["text"],"demo")
        with self.assertRaises(ValueError):
            self.a.start(chat,decision=decision)

    def test_reject_and_binding(self):
        chat = self.run_text("/remember hello")
        other = self.run_text("/tasks")
        with self.assertRaises(ValueError):
            self.a.start(other,decision=dict(id=self.db.pending(chat)["id"],allow=True))
        self.review(chat,False)
        self.assertFalse(self.db.items("memory"))

    def test_files(self):
        text = '/write {"filename":"todo.md","content":"first"}'
        self.review(self.run_text(text))
        chat = self.run_text(text.replace("first","second"))
        self.review(chat)
        self.assertIn("exists",self.idle(chat))
        self.assertEqual(self.a.tools.read("todo.md"),"first")
        for path in ["../secret.txt","C:\\secret.txt","/root.txt","con.txt",".env","test.bat"]:
            with self.assertRaises(ValueError):
                self.a.tools.path(path)

    def test_restart(self):
        chat = self.run_text("/task temp")
        self.db.add("memory","test")
        other = Agent(self.c)
        self.addCleanup(other.db.conn.close)
        self.assertFalse(other.db.pending(chat))
        self.assertEqual(other.db.items("memory")[0]["text"],"test")

    def test_schedules(self):
        due = time.time()+60
        when = datetime.fromtimestamp(due,timezone.utc).isoformat()
        self.db.schedule(when,"daily","/tasks")
        self.assertIsNone(self.db.claim(due-20))
        self.assertEqual(self.db.claim(due+172805),"/tasks")
        self.assertIsNone(self.db.claim(due+172806))
        self.db.schedule(when,"once","/help")
        self.assertEqual(self.db.claim(due+1),"/help")
        self.assertIsNone(self.db.claim(due+1))

    def test_no_secrets(self):
        os.environ["GITHUB_TOKEN"]="test-credential"
        self.assertNotIn("test-credential",json.dumps(state(self.a,"")))
        self.assertNotIn("email",self.a.tools.specs)
        with self.assertRaises(ValueError):
            endpoint("http://example.com",True)

    def test_custom_api_and_remote(self):
        (self.root/"config.toml").write_text("""
[api.lookup]
url="https://example.org/find"
method="GET"
fields=["ref"]
description="lookup"
key_env="TEST_KEY"
""")
        (self.root/".env").write_text("TEST_KEY=test-key\nGITHUB_TOKEN=token\n")
        self.a = Agent(Config(self.root))
        self.db = self.a.db
        self.addCleanup(self.db.conn.close)
        with patch("relay.tools.request",return_value={"ok":True}) as mock:
            chat = self.run_text("/api_lookup demo")
            mock.assert_not_called()
            self.review(chat)
            mock.assert_called_once_with("https://example.org/find",token="test-key",query={"ref":"demo"})
            self.assertNotIn("test-key",json.dumps(state(self.a,chat)))
            chat = self.run_text('/issue {"repo":"foo/test","title":"test","body":"details"}')
            self.review(chat,False)
            self.assertEqual(mock.call_count,1)

    def serve(self, handler):
        server = ThreadingHTTPServer(("127.0.0.1",0),handler)
        server.agent = self.a
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_port

    def test_http(self):
        port = self.serve(Handler)
        client = HTTPConnection("127.0.0.1",port,timeout=3)
        for path in ["/","/app.js","/app.css","/.env"]:
            client.request("GET",path)
            res = client.getresponse()
            self.assertEqual(res.status,404 if path=="/.env" else 200)
            res.read()
        for origin,expected in [("https://other.example",403),(f"http://127.0.0.1:{port}",200)]:
            client.request("POST","/api/state","{}",{"Content-Type":"application/json","Origin":origin})
            res = client.getresponse()
            self.assertEqual(res.status,expected)
            res.read()
        client.close()

    def test_model_tool_roundtrip(self):
        seen = []
        class Provider(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                if len(seen)==1:
                    msg = {"tool_calls":[{"id":"call1","function":{"name":"tasks","arguments":"{}"}},
                          {"id":"call2","function":{"name":"task","arguments":'{"text":"demo"}'}}]}
                else:
                    msg = {"content":"Added demo"}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"choices":[{"message":msg}]}).encode())
        port = self.serve(Provider)
        self.c.base = f"http://127.0.0.1:{port}/v1"
        chat = self.run_text("Check tasks and add demo")
        self.assertEqual(len(seen),1,self.idle(chat))
        self.review(chat)
        self.assertEqual(self.idle(chat),"Added demo")
        self.assertEqual([m["tool_call_id"] for m in seen[1]["messages"][-2:]],["call1","call2"])

    def test_duplicate_call(self):
        call = {"id":"1","function":{"name":"task","arguments":'{"text":"one"}'}}
        with patch.object(self.a,"ask",return_value={"tool_calls":[call,call]}):
            chat = self.run_text("add one")
            self.review(chat)
            self.assertIn("duplicate",self.idle(chat))
            self.assertEqual(len(self.db.items("task")),1)

    def test_integrations(self):
        os.environ.update(GOOGLE_ACCESS_TOKEN="fake",TELEGRAM_BOT_TOKEN="fake",TELEGRAM_CHAT_ID="123",
                          BRAVE_API_KEY="fake",GITHUB_TOKEN="fake")
        from relay.tools import Tools
        tools = Tools(self.c,self.db)
        with patch("relay.tools.request") as req:
            req.return_value = {"id":"abc"}
            self.assertEqual(tools.send("hello@example.org","Hi","Test"),"abc")
            self.assertIn("raw",req.call_args.kwargs["body"])
            req.return_value = {"items":[]}
            self.assertEqual(tools.agenda(),[])
            req.return_value = {"result":{"message_id":2}}
            self.assertEqual(tools.telegram("hi"),{"message_id":2})
            req.return_value = {"web":{"results":[{"title":"example"}]}}
            self.assertEqual(tools.search("test")[0]["title"],"example")
            req.return_value = [{"title":"demo","html_url":"url"}]
            self.assertEqual(tools.issues("a/b")[0]["url"],"url")
