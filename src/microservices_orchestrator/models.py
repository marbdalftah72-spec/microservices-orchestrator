"""Core domain models."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from enum import Enum
import time, uuid

def _id(p): return f"{p}-{uuid.uuid4().hex[:12]}"
def now(): return time.time()

class ServiceStatus(str,Enum):
    ACTIVE="active"; DEGRADED="degraded"; DOWN="down"; MAINTENANCE="maintenance"
class InstanceStatus(str,Enum):
    PENDING="pending"; RUNNING="running"; UNHEALTHY="unhealthy"; STOPPED="stopped"; DRAINING="draining"
class DeploymentStrategy(str,Enum):
    ROLLING="rolling"; BLUE_GREEN="blue_green"; CANARY="canary"; RECREATE="recreate"
class NodeStatus(str,Enum):
    READY="ready"; NOT_READY="not_ready"; DRAINING="draining"; OFFLINE="offline"

@dataclass
class Resources:
    cpu_millicores:int=250; memory_mb:int=256; disk_mb:int=512
    def fits_in(self, cpu, mem, disk): return self.cpu_millicores<=cpu and self.memory_mb<=mem and self.disk_mb<=disk
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls,d): return cls(**{k:int(d.get(k,cls.__dataclass_fields__[k].default)) for k in ("cpu_millicores","memory_mb","disk_mb")})

@dataclass
class HealthCheck:
    path:str="/health"; interval_s:int=10; timeout_s:int=3; failure_threshold:int=3; success_threshold:int=1
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls,d): return cls(**{k:d[k] for k in cls.__dataclass_fields__ if k in d}) if d else cls()

@dataclass
class Service:
    name:str; image:str; version:str="1.0.0"; replicas:int=1; port:int=8080
    resources:Resources=field(default_factory=Resources)
    health:HealthCheck=field(default_factory=HealthCheck)
    labels:dict=field(default_factory=dict); env:dict=field(default_factory=dict)
    dependencies:list=field(default_factory=list); namespace:str="default"
    status:str="active"; id:str=field(default_factory=lambda:_id("svc")); created_at:float=field(default_factory=now)
    def qualified_name(self): return f"{self.namespace}/{self.name}"
    def to_dict(self):
        d=asdict(self); return d
    @classmethod
    def from_dict(cls,d):
        d=dict(d); d["resources"]=Resources.from_dict(d.get("resources") or {}); d["health"]=HealthCheck.from_dict(d.get("health") or {})
        return cls(**{k:v for k,v in d.items() if k in cls.__dataclass_fields__})

@dataclass
class Node:
    name:str; cpu_millicores:int=4000; memory_mb:int=8192; disk_mb:int=51200
    labels:dict=field(default_factory=dict); zone:str="zone-a"; status:str="ready"
    used_cpu:int=0; used_memory:int=0; used_disk:int=0
    id:str=field(default_factory=lambda:_id("node")); created_at:float=field(default_factory=now)
    @property
    def free_cpu(self): return self.cpu_millicores-self.used_cpu
    @property
    def free_memory(self): return self.memory_mb-self.used_memory
    @property
    def free_disk(self): return self.disk_mb-self.used_disk
    def utilization(self):
        return {"cpu": round(self.used_cpu/max(1,self.cpu_millicores),4),
                "memory": round(self.used_memory/max(1,self.memory_mb),4),
                "disk": round(self.used_disk/max(1,self.disk_mb),4)}
    def reserve(self,r):
        if not r.fits_in(self.free_cpu,self.free_memory,self.free_disk): return False
        self.used_cpu+=r.cpu_millicores; self.used_memory+=r.memory_mb; self.used_disk+=r.disk_mb; return True
    def release(self,r):
        self.used_cpu=max(0,self.used_cpu-r.cpu_millicores); self.used_memory=max(0,self.used_memory-r.memory_mb); self.used_disk=max(0,self.used_disk-r.disk_mb)
    def to_dict(self): d=asdict(self); d["free"]={"cpu":self.free_cpu,"memory":self.free_memory,"disk":self.free_disk}; d["utilization"]=self.utilization(); return d
    @classmethod
    def from_dict(cls,d): return cls(**{k:v for k,v in d.items() if k in cls.__dataclass_fields__})

@dataclass
class Instance:
    service_id:str; service_name:str; node_id:str=""; version:str="1.0.0"; status:str="pending"
    host:str="127.0.0.1"; port:int=8080; weight:int=1; connections:int=0; restarts:int=0
    consecutive_failures:int=0; consecutive_successes:int=0
    id:str=field(default_factory=lambda:_id("inst")); created_at:float=field(default_factory=now); last_heartbeat:float=field(default_factory=now)
    def endpoint(self): return f"http://{self.host}:{self.port}"
    def to_dict(self): d=asdict(self); d["endpoint"]=self.endpoint(); return d
    @classmethod
    def from_dict(cls,d): return cls(**{k:v for k,v in d.items() if k in cls.__dataclass_fields__})

@dataclass
class Deployment:
    service_name:str; from_version:str; to_version:str; strategy:str="rolling"; status:str="pending"
    progress:int=0; history:list=field(default_factory=list); namespace:str="default"
    id:str=field(default_factory=lambda:_id("dep")); created_at:float=field(default_factory=now)
    def record(self,msg): self.history.append({"at":now(),"message":msg})
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls,d): return cls(**{k:v for k,v in d.items() if k in cls.__dataclass_fields__})
