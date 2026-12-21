"""Ingress routes, traffic policies and network policy checks."""
from __future__ import annotations
from dataclasses import dataclass, field
from .validation import require, validate_name, validate_percentage
from .errors import NotFoundError, ConflictError
@dataclass
class Route:
    host:str; path:str; service:str; namespace:str="default"; weight:int=100; strip_prefix:bool=False
    def matches(self,host,path):
        return (self.host in ("*",host)) and path.startswith(self.path)
    def to_dict(self): return {"host":self.host,"path":self.path,"service":self.service,"namespace":self.namespace,"weight":self.weight,"strip_prefix":self.strip_prefix}
class Networking:
    def __init__(self):
        self.routes=[]; self.policies={}  # service -> {allow_from:[...], deny_from:[...]}
        self.rate_limits={}
    def add_route(self,host,path,service,namespace="default",weight=100):
        require(isinstance(host,str) and host,"host required")
        require(isinstance(path,str) and path.startswith("/"),"path must start with /")
        validate_name(service,"service"); require(1<=weight<=1000,"weight out of range")
        route=Route(host,path,service,namespace,weight); self.routes.append(route); return route
    def remove_route(self,host,path):
        before=len(self.routes); self.routes=[r for r in self.routes if not (r.host==host and r.path==path)]
        if len(self.routes)==before: raise NotFoundError(f"route not found: {host}{path}")
        return True
    def match(self,host,path):
        hits=[r for r in self.routes if r.matches(host,path)]
        if not hits: return None
        # longest path wins, then highest weight
        return max(hits,key=lambda r:(len(r.path),r.weight))
    def list_routes(self): return [r.to_dict() for r in self.routes]
    def set_policy(self,service,allow_from=None,deny_from=None):
        validate_name(service,"service")
        self.policies[service]={"allow_from":list(allow_from or []),"deny_from":list(deny_from or [])}
        return self.policies[service]
    def can_communicate(self,source,target):
        pol=self.policies.get(target)
        if not pol: return True
        if source in pol["deny_from"] or "*" in pol["deny_from"]: return False
        if pol["allow_from"]: return source in pol["allow_from"] or "*" in pol["allow_from"]
        return True
    def set_rate_limit(self,service,requests_per_minute):
        validate_name(service,"service"); require(isinstance(requests_per_minute,int) and requests_per_minute>0,"rate limit must be positive")
        self.rate_limits[service]=requests_per_minute; return requests_per_minute
    def check_rate(self,service,requests_in_window):
        limit=self.rate_limits.get(service)
        return True if limit is None else requests_in_window<=limit
    def traffic_split(self,service,canary_percent):
        validate_percentage(canary_percent,"canary_percent")
        return {"stable":100-canary_percent,"canary":float(canary_percent),"service":service}
