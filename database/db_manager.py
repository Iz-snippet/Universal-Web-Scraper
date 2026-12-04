"""SQLite-backed local task history."""
import json
import sqlite3
from config.settings import DATABASE_PATH

class HistoryStore:
    def __init__(self,path=DATABASE_PATH):
        self.path=path
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, url TEXT NOT NULL, status TEXT NOT NULL, record_count INTEGER NOT NULL, fields TEXT NOT NULL, method TEXT NOT NULL, error TEXT NOT NULL DEFAULT '', records TEXT NOT NULL DEFAULT '[]')")
    def _connect(self): return sqlite3.connect(self.path,timeout=10)
    def save_task(self,url,status,records,fields,method,error=""):
        with self._connect() as db:
            db.execute("INSERT INTO tasks(url,status,record_count,fields,method,error,records) VALUES(?,?,?,?,?,?,?)",(url,status,len(records),json.dumps(fields,ensure_ascii=False),method,error[:1000],json.dumps(records,ensure_ascii=False,default=str)))
    def list_tasks(self,with_records=False):
        with self._connect() as db:
            db.row_factory=sqlite3.Row
            rows=db.execute("SELECT * FROM tasks ORDER BY id DESC LIMIT 200").fetchall()
        out=[]
        for r in rows:
            item={"id":r["id"],"created_at":r["created_at"],"url":r["url"],"status":r["status"],"record_count":r["record_count"],"fields":json.loads(r["fields"]),"method":r["method"],"error":r["error"]}
            if with_records: item["records"]=json.loads(r["records"])
            out.append(item)
        return out
    def get_records(self,task_id):
        with self._connect() as db:
            row=db.execute("SELECT records FROM tasks WHERE id=?",(int(task_id),)).fetchone()
        return json.loads(row[0]) if row else []
