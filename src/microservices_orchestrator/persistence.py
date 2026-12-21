"""JSON snapshot persistence (atomic writes) and SQLite audit log."""
from __future__ import annotations
import json, os, sqlite3, tempfile, time
class SnapshotStore:
    def __init__(self,path): self.path=str(path)
    def save(self,data):
        directory=os.path.dirname(os.path.abspath(self.path)); os.makedirs(directory,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=directory,suffix=".tmp")
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as fh: json.dump(data,fh,indent=2,sort_keys=True)
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        return self.path
    def load(self):
        if not os.path.exists(self.path): return None
        with open(self.path,encoding="utf-8") as fh: return json.load(fh)
    def exists(self): return os.path.exists(self.path)
class AuditLog:
    def __init__(self,path=":memory:"):
        self.conn=sqlite3.connect(path)
        self.conn.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at REAL, actor TEXT, action TEXT, target TEXT, detail TEXT)")
        self.conn.commit()
    def record(self,actor,action,target="",detail=""):
        cur=self.conn.execute("INSERT INTO audit(at,actor,action,target,detail) VALUES(?,?,?,?,?)",
                              (time.time(),actor,action,target,str(detail)))
        self.conn.commit(); return cur.lastrowid
    def query(self,action=None,actor=None,limit=100):
        sql="SELECT id,at,actor,action,target,detail FROM audit WHERE 1=1"; args=[]
        if action: sql+=" AND action=?"; args.append(action)
        if actor: sql+=" AND actor=?"; args.append(actor)
        sql+=" ORDER BY id DESC LIMIT ?"; args.append(int(limit))
        cols=["id","at","actor","action","target","detail"]
        return [dict(zip(cols,row)) for row in self.conn.execute(sql,args)]
    def count(self): return self.conn.execute("SELECT COUNT(*) FROM audit").fetchone()[0]
    def close(self): self.conn.close()
