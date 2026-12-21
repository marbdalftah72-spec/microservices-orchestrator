"""Versioned configuration store with rollback and diff."""
from __future__ import annotations
import copy, time
from .errors import NotFoundError, ValidationError
class ConfigStore:
    def __init__(self,events=None):
        self._data={}; self._versions={}; self.events=events
    def set(self,key,value,namespace="default"):
        if not isinstance(key,str) or not key: raise ValidationError("config key required")
        full=f"{namespace}/{key}"
        hist=self._versions.setdefault(full,[])
        hist.append({"version":len(hist)+1,"value":copy.deepcopy(value),"at":time.time()})
        self._data[full]=copy.deepcopy(value)
        if self.events: self.events.publish("config.updated",{"key":full,"version":len(hist)})
        return len(hist)
    def get(self,key,namespace="default",default=None):
        return copy.deepcopy(self._data.get(f"{namespace}/{key}",default))
    def require(self,key,namespace="default"):
        full=f"{namespace}/{key}"
        if full not in self._data: raise NotFoundError(f"config not found: {full}")
        return copy.deepcopy(self._data[full])
    def delete(self,key,namespace="default"):
        full=f"{namespace}/{key}"
        if full not in self._data: raise NotFoundError(f"config not found: {full}")
        del self._data[full]; return True
    def list_keys(self,namespace=None):
        return sorted(k for k in self._data if namespace is None or k.startswith(namespace+"/"))
    def history(self,key,namespace="default"):
        return copy.deepcopy(self._versions.get(f"{namespace}/{key}",[]))
    def rollback(self,key,version,namespace="default"):
        hist=self.history(key,namespace)
        for entry in hist:
            if entry["version"]==version:
                return self.set(key,entry["value"],namespace)
        raise NotFoundError(f"config version not found: {key} v{version}")
    def diff(self,key,v1,v2,namespace="default"):
        hist={e["version"]:e["value"] for e in self.history(key,namespace)}
        if v1 not in hist or v2 not in hist: raise NotFoundError("config version not found")
        a,b=hist[v1],hist[v2]
        if isinstance(a,dict) and isinstance(b,dict):
            return {"added":{k:b[k] for k in b if k not in a},
                    "removed":{k:a[k] for k in a if k not in b},
                    "changed":{k:{"from":a[k],"to":b[k]} for k in a if k in b and a[k]!=b[k]}}
        return {"from":a,"to":b,"changed":a!=b}
