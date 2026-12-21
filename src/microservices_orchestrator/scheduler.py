"""Placement scheduler: filters + scoring (spread / binpack / zone-aware)."""
from __future__ import annotations
from .errors import SchedulingError
class Scheduler:
    def __init__(self, registry, strategy="spread"):
        self.registry=registry; self.strategy=strategy
    def candidates(self,service,required_labels=None):
        out=[]
        for node in self.registry.list_nodes(status="ready"):
            if not service.resources.fits_in(node.free_cpu,node.free_memory,node.free_disk): continue
            if required_labels and any(node.labels.get(k)!=str(v) for k,v in required_labels.items()): continue
            out.append(node)
        return out
    def score(self,node,service,existing_counts=None):
        util=node.utilization(); avg=(util["cpu"]+util["memory"])/2
        if self.strategy=="binpack": base=avg*100
        else: base=(1-avg)*100
        # anti-affinity: penalise nodes already hosting this service
        count=(existing_counts or {}).get(node.name,0)
        return round(base-count*15,4)
    def schedule(self,service,count=1,required_labels=None,existing_counts=None):
        counts=dict(existing_counts or {}); placements=[]
        for _ in range(count):
            cands=self.candidates(service,required_labels)
            if not cands: raise SchedulingError(f"no node can fit {service.qualified_name()} ({service.resources.cpu_millicores}m cpu, {service.resources.memory_mb}Mi)")
            best=max(cands,key=lambda n:self.score(n,service,counts))
            if not best.reserve(service.resources): raise SchedulingError("reservation failed")
            counts[best.name]=counts.get(best.name,0)+1; placements.append(best)
        return placements
    def explain(self,service):
        rows=[]
        for node in self.registry.list_nodes():
            fits=service.resources.fits_in(node.free_cpu,node.free_memory,node.free_disk)
            rows.append({"node":node.name,"status":node.status,"zone":node.zone,"fits":fits and node.status=="ready",
                         "score":self.score(node,service) if node.status=="ready" else None,
                         "free":{"cpu":node.free_cpu,"memory":node.free_memory,"disk":node.free_disk}})
        return sorted(rows,key=lambda r:-(r["score"] or -1))
    def capacity_summary(self):
        nodes=self.registry.list_nodes()
        return {"nodes":len(nodes),"ready":len([n for n in nodes if n.status=="ready"]),
            "cpu_total":sum(n.cpu_millicores for n in nodes),"cpu_free":sum(n.free_cpu for n in nodes),
            "memory_total":sum(n.memory_mb for n in nodes),"memory_free":sum(n.free_memory for n in nodes)}
