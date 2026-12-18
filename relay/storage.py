import json
import sqlite3
import threading
import time
import uuid
from .tools import timestamp


def uid():
    return uuid.uuid4().hex


class Store:
    def __init__(self, path):
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY,title TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS routes(chat TEXT PRIMARY KEY,model TEXT,tools INTEGER);
        CREATE TABLE IF NOT EXISTS messages(chat TEXT,role TEXT,content TEXT,created REAL);
        CREATE INDEX IF NOT EXISTS messages_chat ON messages(chat);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT,text TEXT,done INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,prompt TEXT,due REAL,repeat TEXT,active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS audit(chat TEXT,tool TEXT,status TEXT,created REAL);
        CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY,chat TEXT UNIQUE,payload TEXT,created REAL);
        """)

    def sql(self, query, *args):
        with self.lock:
            return [dict(row) for row in self.conn.execute(query,args)]

    def route(self, chat):
        rows = self.sql("SELECT model AS id,tools FROM routes WHERE chat=?",chat)
        return rows[0] if rows else None

    def chat(self, title, route=None):
        key = uid()
        self.sql("INSERT INTO chats VALUES(?,?,?)",key,title[:65],time.time())
        if route:
            self.sql("INSERT INTO routes VALUES(?,?,?)",key,route["id"],int(route["tools"]))
        return key

    def log(self, chat, role, content):
        now = time.time()
        self.sql("INSERT INTO messages VALUES(?,?,?,?)",chat,role,content,now)
        self.sql("UPDATE chats SET updated=? WHERE id=?",now,chat)

    def history(self, chat, n=300):
        return self.sql("SELECT * FROM messages WHERE chat=? ORDER BY rowid DESC LIMIT ?",chat,n)[::-1]

    def audit(self, chat, tool, status):
        self.sql("INSERT INTO audit VALUES(?,?,?,?)",chat,tool,status,time.time())

    def items(self, kind):
        return self.sql("SELECT * FROM items WHERE kind=? ORDER BY done,id DESC",kind)

    def add(self, kind, text):
        return self.sql("INSERT INTO items(kind,text) VALUES(?,?) RETURNING id,kind,text",kind,text)[0]

    def complete(self, id):
        rows = self.sql("UPDATE items SET done=1 WHERE kind='task' AND id=? RETURNING text",id)
        if not rows:
            raise ValueError("No such task")
        return "Completed "+rows[0]["text"]

    def check_schedule(self, when, repeat, prompt):
        if repeat not in ("once","daily","weekly") or timestamp(when) <= time.time() or len(prompt)>4000:
            raise ValueError("Choose a future time, once/daily/weekly and up to 4,000 characters")

    def schedule(self, when, repeat, prompt):
        self.check_schedule(when,repeat,prompt)
        self.sql("INSERT INTO jobs(id,prompt,due,repeat) VALUES(?,?,?,?)",uid(),prompt,timestamp(when),repeat)
        return f"Scheduled {repeat} from {when}"

    def claim(self, now):
        with self.lock:
            rows = self.sql("SELECT * FROM jobs WHERE active=1 AND due<=? ORDER BY due LIMIT 1",now)
            if not rows:
                return None
            job = rows[0]
            step = {"daily":86400,"weekly":604800,"once":0}[job["repeat"]]
            due = job["due"]
            if step:
                due += (1 + (now-due)//step)*step
            self.sql("UPDATE jobs SET due=?,active=? WHERE id=?",due,int(bool(step)),job["id"])
            return job["prompt"]

    def save(self, chat, state):
        self.sql("INSERT INTO pending VALUES(?,?,?,?)",uid(),chat,json.dumps(state),time.time())

    def pending(self, chat):
        rows = self.sql("SELECT * FROM pending WHERE chat=?",chat)
        if rows:
            row = rows[0]
            state = json.loads(row["payload"])
            return dict(id=row["id"],name=state["name"],args=state["args"],label=state["label"])

    def take(self, chat, key):
        rows = self.sql("DELETE FROM pending WHERE chat=? AND id=? RETURNING payload",chat,key)
        if not rows:
            raise ValueError("Already handled or expired. Refresh this chat.")
        return json.loads(rows[0]["payload"])
