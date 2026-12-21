"""Namespace quotas and admission control."""
from __future__ import annotations
from .errors import QuotaExceeded
from .validation import require
class QuotaManager:
    def __init__(self): self.quotas={}
    def set_quota(self,namespace,max_services=100,max_replicas=500,max_cpu_millicores=64000,max_memory_mb=262144):
        require(max_services>0 and max_replicas>0,"quota limits must be positive")
        self.quotas[namespace]={"max_services":max_services,"max_replicas":max_replicas,
            "max_cpu_millicores":max_cpu_millicores,"max_memory_mb":max_memory_mb}
        return self.quotas[namespace]
    def check(self,namespace,services):
        """services: iterable of Service in that namespace (including the proposed one)."""
        q=self.quotas.get(namespace)
        if not q: return True
        services=list(services)
        if len(services)>q["max_services"]: raise QuotaExceeded(f"namespace {namespace}: service quota {q['max_services']} exceeded")
        replicas=sum(s.replicas for s in services)
        if replicas>q["max_replicas"]: raise QuotaExceeded(f"namespace {namespace}: replica quota {q['max_replicas']} exceeded")
        cpu=sum(s.replicas*s.resources.cpu_millicores for s in services)
        if cpu>q["max_cpu_millicores"]: raise QuotaExceeded(f"namespace {namespace}: cpu quota exceeded ({cpu}>{q['max_cpu_millicores']})")
        mem=sum(s.replicas*s.resources.memory_mb for s in services)
        if mem>q["max_memory_mb"]: raise QuotaExceeded(f"namespace {namespace}: memory quota exceeded ({mem}>{q['max_memory_mb']})")
        return True
    def usage(self,namespace,services):
        services=list(services); q=self.quotas.get(namespace,{})
        return {"namespace":namespace,"services":len(services),"replicas":sum(s.replicas for s in services),
            "cpu_millicores":sum(s.replicas*s.resources.cpu_millicores for s in services),
            "memory_mb":sum(s.replicas*s.resources.memory_mb for s in services),"quota":q}
