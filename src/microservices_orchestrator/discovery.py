"""Service discovery over registered instances."""
from __future__ import annotations
class Discovery:
    def __init__(self, orchestrator): self.orch=orchestrator
    def resolve(self,name,namespace="default",healthy_only=True):
        svc=self.orch.registry.get_service(name,namespace)
        insts=self.orch.instances_for(svc.name,namespace)
        if healthy_only: insts=[i for i in insts if i.status=="running"]
        return [i.endpoint() for i in insts]
    def resolve_one(self,name,namespace="default"):
        eps=self.resolve(name,namespace)
        return eps[0] if eps else None
    def catalog(self):
        out={}
        for svc in self.orch.registry.list_services():
            out[svc.qualified_name()]={"version":svc.version,"port":svc.port,
                "endpoints":self.resolve(svc.name,svc.namespace,healthy_only=False),
                "healthy":len(self.resolve(svc.name,svc.namespace))}
        return out
    def dependency_graph(self):
        return {s.qualified_name():list(s.dependencies) for s in self.orch.registry.list_services()}
    def transitive_dependencies(self,name,namespace="default"):
        seen=[]; stack=list(self.orch.registry.get_service(name,namespace).dependencies)
        while stack:
            dep=stack.pop(0)
            if dep in seen: continue
            seen.append(dep)
            if self.orch.registry.has_service(dep,namespace):
                stack.extend(self.orch.registry.get_service(dep,namespace).dependencies)
        return seen
    def find_cycles(self):
        graph={s.name:s.dependencies for s in self.orch.registry.list_services()}
        cycles=[]; visited=set(); stack=[]
        def dfs(n):
            if n in stack:
                cycles.append(stack[stack.index(n):]+[n]); return
            if n in visited: return
            visited.add(n); stack.append(n)
            for d in graph.get(n,[]): dfs(d)
            stack.pop()
        for n in graph: dfs(n)
        return cycles
