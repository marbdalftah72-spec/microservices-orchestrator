"""Service and node registry."""
from __future__ import annotations
from .models import Service, Node, Resources, HealthCheck
from .errors import NotFoundError, ConflictError
from .validation import validate_service_payload, validate_node_payload, validate_labels

class Registry:
    def __init__(self, events=None):
        self.services={}; self.nodes={}; self.events=events
    def _emit(self,t,p):
        if self.events: self.events.publish(t,p)
    # services
    def register_service(self,payload):
        validate_service_payload(payload)
        ns=payload.get("namespace","default"); key=f"{ns}/{payload['name']}"
        if key in self.services: raise ConflictError(f"service already registered: {key}")
        svc=Service(name=payload["name"],image=payload["image"],version=payload.get("version","1.0.0"),
            replicas=payload.get("replicas",1),port=payload.get("port",8080),namespace=ns,
            resources=Resources.from_dict(payload.get("resources") or {}),
            health=HealthCheck.from_dict(payload.get("health") or {}),
            labels=validate_labels(payload.get("labels") or {}),env=dict(payload.get("env") or {}),
            dependencies=list(payload.get("dependencies") or []))
        self.services[key]=svc; self._emit("service.registered",{"service":key}); return svc
    def get_service(self,name,namespace="default"):
        key=name if "/" in name else f"{namespace}/{name}"
        if key not in self.services: raise NotFoundError(f"service not found: {key}")
        return self.services[key]
    def has_service(self,name,namespace="default"):
        return (name if "/" in name else f"{namespace}/{name}") in self.services
    def update_service(self,name,changes,namespace="default"):
        svc=self.get_service(name,namespace)
        allowed={"image","version","replicas","port","labels","env","dependencies","status"}
        merged=svc.to_dict(); merged.update({k:v for k,v in changes.items() if k in allowed})
        validate_service_payload(merged)
        for k in allowed:
            if k in changes: setattr(svc,k,validate_labels(changes[k]) if k=="labels" else changes[k])
        self._emit("service.updated",{"service":svc.qualified_name()}); return svc
    def deregister_service(self,name,namespace="default"):
        svc=self.get_service(name,namespace); del self.services[svc.qualified_name()]
        self._emit("service.deregistered",{"service":svc.qualified_name()}); return svc
    def list_services(self,namespace=None,label=None):
        out=[s for s in self.services.values() if namespace is None or s.namespace==namespace]
        if label:
            k,v=label; out=[s for s in out if s.labels.get(k)==str(v)]
        return sorted(out,key=lambda s:s.qualified_name())
    def namespaces(self): return sorted({s.namespace for s in self.services.values()})
    # nodes
    def register_node(self,payload):
        validate_node_payload(payload)
        if payload["name"] in self.nodes: raise ConflictError(f"node already registered: {payload['name']}")
        node=Node(name=payload["name"],cpu_millicores=payload.get("cpu_millicores",4000),
            memory_mb=payload.get("memory_mb",8192),disk_mb=payload.get("disk_mb",51200),
            labels=validate_labels(payload.get("labels") or {}),zone=payload.get("zone","zone-a"))
        self.nodes[node.name]=node; self._emit("node.registered",{"node":node.name}); return node
    def get_node(self,name):
        # accept id or name
        if name in self.nodes: return self.nodes[name]
        for n in self.nodes.values():
            if n.id==name: return n
        raise NotFoundError(f"node not found: {name}")
    def remove_node(self,name):
        node=self.get_node(name); del self.nodes[node.name]; self._emit("node.removed",{"node":node.name}); return node
    def list_nodes(self,status=None):
        return sorted([n for n in self.nodes.values() if status is None or n.status==status],key=lambda n:n.name)
    def set_node_status(self,name,status):
        from .validation import require
        require(status in ("ready","not_ready","draining","offline"),f"invalid node status {status}")
        node=self.get_node(name); node.status=status; return node
