import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from .config import Config, ROOT
from .agent import Agent
from .gateway import MODES
from .network import request, ServiceError


def state(agent, chat):
    db = agent.db
    with agent.lock:
        chats = db.sql("""SELECT chats.*, EXISTS(SELECT 1 FROM pending WHERE chat=chats.id) AS review
                          FROM chats ORDER BY updated DESC""")
        route = db.route(chat)
        gateway = dict(configured=bool(agent.c.gateway_key), modes=MODES,
                       host=urlsplit(agent.c.gateway_base).hostname, fallback=agent.c.gateway_fallback)
        return dict(route=route,gateway=gateway,chat=chat, chats=chats, history=db.history(chat), pending=db.pending(chat),
                    busy=list(agent.busy), tasks=db.items("task"), memory=db.items("memory"),
                    jobs=db.sql("SELECT * FROM jobs WHERE active=1 ORDER BY due"),
                    audit=db.sql("SELECT * FROM audit ORDER BY rowid DESC LIMIT 100"),
                    tools={name:spec["function"] for name,spec in agent.tools.specs.items()},
                    review=agent.tools.review, model=agent.c.model, local=agent.c.local,
                    host=urlsplit(agent.c.base).hostname)


def local_model_status(config):
    """Read the configured loopback catalog without sending chat content."""
    if not config.local:
        return {"status": "remote"}
    try:
        response = request(config.base + "/models", token=config.key, timeout=3)
    except ServiceError as exc:
        return {"status": "unreachable" if not exc.status else "unknown"}
    except ValueError:
        return {"status": "unknown"}
    models = response.get("data") if isinstance(response, dict) else None
    if not isinstance(models, list):
        return {"status": "unknown"}
    ids = {m["id"] for m in models if isinstance(m, dict) and isinstance(m.get("id"), str)}
    if models and not ids:
        return {"status": "unknown"}
    return {"status": "listed" if config.model in ids else "missing"}


def handle(a, route, body):
    chat = body.get("chat","")
    if route=="state":
        return state(a,chat)
    if route=="local-model":
        return local_model_status(a.c)
    if route=="models":
        return {"models":a.gateway.discover(body.get("refresh") is True)}
    if route=="chat":
        text = body["text"].strip()
        if not 1<=len(text)<=16000:
            raise ValueError("Enter a message up to 16,000 characters")
        return {"chat":a.start(chat,text,model=body.get("model",""))}
    if route=="review" and type(body["allow"]) is bool:
        return {"chat":a.start(chat,decision=body)}
    if route=="remove":
        a.db.sql("DELETE FROM items WHERE id=?",body["id"])
    elif route=="toggle":
        a.db.sql("UPDATE items SET done=1-done WHERE id=? AND kind='task'",body["id"])
    elif route=="cancel":
        a.db.sql("UPDATE jobs SET active=0 WHERE id=?",body["id"])
    elif route=="delete":
        with a.lock:
            if chat in a.busy:
                raise ValueError("Wait for the run to finish")
            for table in ("pending","messages","routes"):
                a.db.sql("DELETE FROM "+table+" WHERE chat=?",chat)
            a.db.sql("DELETE FROM chats WHERE id=?",chat)
    elif route=="add" and body["kind"] in ("task","memory"):
        text = body["text"].strip()
        if not 1<=len(text)<=2000:
            raise ValueError("Enter up to 2,000 characters")
        a.db.add(body["kind"],text)
    elif route=="schedule":
        a.db.schedule(body["when"],body["repeat"],body["prompt"])
    else:
        raise ValueError("Unknown action")
    return {"ok":True}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self, status, content, mime="application/json"):
        data = content if isinstance(content,bytes) else json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}",f"localhost:{port}")

    def do_GET(self):
        files = {"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),
                 "/app.css":("app.css","text/css")}
        if not self.valid() or self.path not in files:
            return self.reply(404,{})
        name,mime = files[self.path]
        self.reply(200,(ROOT/"web"/name).read_bytes(),mime)

    def do_POST(self):
        if (not self.valid() or self.headers.get("Origin")!="http://"+self.headers["Host"]
            or self.headers.get("Content-Type")!="application/json" or not self.path.startswith("/api/")):
            return self.reply(403,{"error":"Open Relay directly on localhost"})
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0<size<=100000:
                raise ValueError("Invalid request size")
            body = json.loads(self.rfile.read(size))
            result = handle(self.server.agent,self.path[5:],body)
        except ValueError as e:
            return self.reply(400,{"error":str(e)})
        except (KeyError,TypeError,AttributeError):
            return self.reply(400,{"error":"Invalid request"})
        except Exception:
            return self.reply(500,{"error":"Internal error. Check local storage."})
        self.reply(200,result)


def serve(port, launch):
    with ThreadingHTTPServer(("127.0.0.1",port),Handler) as server:
        agent = server.agent = Agent(Config())
        stop = threading.Event()

        def scheduler():
            while not stop.wait(5):
                agent.tick()

        threading.Thread(target=scheduler,daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Relay is running at {url}  |  Ctrl+C to stop",flush=True)
        if launch:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
