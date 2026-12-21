"""DAG workflow / pipeline runner with retries."""
from __future__ import annotations
import time
from .errors import ValidationError
class Workflow:
    def __init__(self,name):
        self.name=name; self.steps={}  # name -> {fn, depends_on, retries}
    def add_step(self,name,fn,depends_on=None,retries=0):
        if name in self.steps: raise ValidationError(f"duplicate step {name}")
        self.steps[name]={"fn":fn,"depends_on":list(depends_on or []),"retries":int(retries)}
        return self
    def order(self):
        result=[]; state={}
        def visit(n,path):
            if state.get(n)=="done": return
            if n in path: raise ValidationError(f"workflow cycle: {' -> '.join(path+[n])}")
            if n not in self.steps: raise ValidationError(f"unknown step dependency: {n}")
            for dep in self.steps[n]["depends_on"]: visit(dep,path+[n])
            state[n]="done"; result.append(n)
        for n in self.steps: visit(n,[])
        return result
    def run(self,context=None):
        context=dict(context or {}); results={}
        for name in self.order():
            step=self.steps[name]; attempts=0; last=None
            while attempts<=step["retries"]:
                attempts+=1
                try:
                    value=step["fn"](context,results)
                    results[name]={"status":"succeeded","value":value,"attempts":attempts}; last=None; break
                except Exception as exc:  # noqa: BLE001 - recorded, then retried/reported
                    last=exc
            if last is not None:
                results[name]={"status":"failed","error":str(last),"attempts":attempts}
                return {"workflow":self.name,"status":"failed","failed_step":name,"steps":results,"at":time.time()}
        return {"workflow":self.name,"status":"succeeded","steps":results,"at":time.time()}
