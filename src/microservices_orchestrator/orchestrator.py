"""Facade tying every subsystem together."""
from __future__ import annotations
import copy
from .events import EventBus
from .registry import Registry
from .scheduler import Scheduler
from .health import HealthManager
from .load_balancer import LoadBalancer
from .config import ConfigStore
from .deployment import DeploymentManager
from .scaling import Autoscaler
from .networking import Networking
from .observability import Observability
from .alerting import AlertManager
from .quota import QuotaManager
from .rbac import AccessControl
from .discovery import Discovery
from .models import Instance, Service, Node
from .errors import NotFoundError
from .validation import validate_replicas
from .persistence import SnapshotStore, AuditLog

class Orchestrator:
    def __init__(self,scheduler_strategy="spread",lb_strategy="round_robin",audit_path=":memory:"):
        self.events=EventBus()
        self.registry=Registry(self.events)
        self.scheduler=Scheduler(self.registry,scheduler_strategy)
        self.health=HealthManager(self.events)
        self.lb=LoadBalancer(lb_strategy)
        self.config=ConfigStore(self.events)
        self.deployments=DeploymentManager(self)
        self.autoscaler=Autoscaler()
        self.networking=Networking()
        self.observability=Observability()
        self.alerts=AlertManager(self.events)
        self.quotas=QuotaManager()
        self.access=AccessControl()
        self.discovery=Discovery(self)
        self.audit=AuditLog(audit_path)
        self.instances={}  # id -> Instance
        self._port_cursor=20000
    # --- nodes / services ---
    def add_node(self,payload,actor="system"):
        node=self.registry.register_node(payload); self.audit.record(actor,"node.register",node.name); return node
    def register_service(self,payload,actor="system",schedule=True):
        svc=self.registry.register_service(payload)
        try:
            peers=self.registry.list_services(namespace=svc.namespace)
            self.quotas.check(svc.namespace,peers)
        except Exception:
            self.registry.deregister_service(svc.name,svc.namespace); raise
        self.audit.record(actor,"service.register",svc.qualified_name(),svc.version)
        if schedule and svc.replicas:
            try: self._schedule_instances(svc,svc.replicas,svc.version)
            except Exception:
                # keep service registered; instances stay pending via reconcile later
                self.observability.logs.log("warning","initial scheduling deferred",service=svc.name)
        return svc
    def _next_port(self):
        self._port_cursor+=1; return self._port_cursor
    def _schedule_instances(self,svc,count,version):
        existing={}
        for i in self.instances_for(svc.name,svc.namespace):
            node=self._node_by_id(i.node_id)
            if node: existing[node.name]=existing.get(node.name,0)+1
        nodes=self.scheduler.schedule(svc,count,existing_counts=existing)
        created=[]
        for node in nodes:
            inst=Instance(service_id=svc.id,service_name=svc.name,node_id=node.id,version=version,
                          status="running",host=node.name,port=self._next_port())
            self.instances[inst.id]=inst; created.append(inst)
            self.events.publish("instance.started",{"instance":inst.id,"service":svc.name,"node":node.name})
        return created
    def _node_by_id(self,node_id):
        for n in self.registry.list_nodes():
            if n.id==node_id: return n
        return None
    def instances_for(self,name,namespace="default"):
        svc=None
        # filter by service_id when resolvable so namespaces stay separate
        if self.registry.has_service(name,namespace):
            svc=self.registry.get_service(name,namespace)
            return [i for i in self.instances.values() if i.service_id==svc.id]
        return [i for i in self.instances.values() if i.service_name==name]
    def all_instances(self): return list(self.instances.values())
    def get_instance(self,instance_id):
        if instance_id not in self.instances: raise NotFoundError(f"instance not found: {instance_id}")
        return self.instances[instance_id]
    def _stop_instance(self,inst):
        svc=None
        for s in self.registry.list_services():
            if s.id==inst.service_id: svc=s; break
        node=self._node_by_id(inst.node_id)
        if node and svc: node.release(svc.resources)
        inst.status="stopped"; del self.instances[inst.id]
        self.events.publish("instance.stopped",{"instance":inst.id,"service":inst.service_name})
    def _replace_instances(self,svc,to_version):
        for inst in list(self.instances_for(svc.name,svc.namespace)):
            self._stop_instance(inst)
        if svc.replicas: self._schedule_instances(svc,svc.replicas,to_version)
    def scale(self,name,replicas,namespace="default",actor="system"):
        validate_replicas(replicas)
        svc=self.registry.get_service(name,namespace)
        current=self.instances_for(name,namespace)
        if replicas>len(current):
            self._schedule_instances(svc,replicas-len(current),svc.version)
        elif replicas<len(current):
            for inst in current[replicas:]: self._stop_instance(inst)
        svc.replicas=replicas
        self.audit.record(actor,"service.scale",svc.qualified_name(),str(replicas))
        self.events.publish("service.scaled",{"service":svc.qualified_name(),"replicas":replicas})
        return svc
    def delete_service(self,name,namespace="default",actor="system"):
        svc=self.registry.get_service(name,namespace)
        for inst in list(self.instances_for(name,namespace)): self._stop_instance(inst)
        self.registry.deregister_service(name,namespace)
        self.audit.record(actor,"service.delete",svc.qualified_name()); return svc
    def drain_node(self,node_name,actor="system"):
        node=self.registry.get_node(node_name)
        self.registry.set_node_status(node_name,"draining")
        moved=0; failed=0
        for inst in [i for i in self.all_instances() if i.node_id==node.id]:
            svc=None
            for s in self.registry.list_services():
                if s.id==inst.service_id: svc=s; break
            self._stop_instance(inst)
            if svc:
                try: self._schedule_instances(svc,1,inst.version); moved+=1
                except Exception: failed+=1
        self.audit.record(actor,"node.drain",node_name,f"moved={moved} failed={failed}")
        return {"node":node_name,"moved":moved,"failed":failed}
    def reconcile(self):
        """Bring running instance counts back to desired replicas."""
        actions=[]
        for svc in self.registry.list_services():
            current=len(self.instances_for(svc.name,svc.namespace))
            if current<svc.replicas:
                try:
                    created=self._schedule_instances(svc,svc.replicas-current,svc.version)
                    actions.append({"service":svc.qualified_name(),"started":len(created)})
                except Exception as exc:
                    actions.append({"service":svc.qualified_name(),"error":str(exc)})
            elif current>svc.replicas:
                for inst in self.instances_for(svc.name,svc.namespace)[svc.replicas:]: self._stop_instance(inst)
                actions.append({"service":svc.qualified_name(),"stopped":current-svc.replicas})
        return actions
    def route_request(self,name,namespace="default",client_key=None):
        svc=self.registry.get_service(name,namespace)
        inst=self.lb.acquire(svc.qualified_name(),self.instances_for(name,namespace),client_key)
        return inst
    def report_health(self,instance_id,healthy):
        inst=self.get_instance(instance_id)
        svc=None
        for s in self.registry.list_services():
            if s.id==inst.service_id: svc=s; break
        return self.health.report(inst,healthy,svc.health if svc else None)
    def autoscale(self,name,cpu_util,memory_util=None,namespace="default"):
        svc=self.registry.get_service(name,namespace)
        decision=self.autoscaler.evaluate(svc.qualified_name(),svc.replicas,cpu_util,memory_util)
        if decision["action"] in ("scale_up","scale_down"):
            self.scale(name,decision["to"],namespace)
        return decision
    # --- snapshot ---
    def snapshot(self):
        return {"services":[s.to_dict() for s in self.registry.list_services()],
                "nodes":[{k:v for k,v in n.to_dict().items() if k not in ("free","utilization")} for n in self.registry.list_nodes()],
                "instances":[i.to_dict() for i in self.all_instances()],
                "config":{k:self.config.get(k.split("/",1)[1],k.split("/",1)[0]) for k in self.config.list_keys()},
                "routes":self.networking.list_routes(),
                "deployments":[d.to_dict() for d in self.deployments.list_deployments()]}
    def save_snapshot(self,path): return SnapshotStore(path).save(self.snapshot())
    @classmethod
    def from_snapshot(cls,data):
        orch=cls()
        for n in data.get("nodes",[]):
            node=Node.from_dict(n); orch.registry.nodes[node.name]=node
        for s in data.get("services",[]):
            svc=Service.from_dict(s); orch.registry.services[svc.qualified_name()]=svc
        for i in data.get("instances",[]):
            inst=Instance.from_dict(i); orch.instances[inst.id]=inst
        for key,value in (data.get("config") or {}).items():
            ns,k=key.split("/",1); orch.config.set(k,value,ns)
        for r in data.get("routes",[]):
            orch.networking.add_route(r["host"],r["path"],r["service"],r.get("namespace","default"),r.get("weight",100))
        from .models import Deployment
        for d in data.get("deployments",[]):
            dep=Deployment.from_dict(d); orch.deployments.deployments[dep.id]=dep
        return orch
    @classmethod
    def load_snapshot(cls,path):
        data=SnapshotStore(path).load()
        if data is None: raise NotFoundError(f"snapshot not found: {path}")
        return cls.from_snapshot(data)
    def status(self):
        from .reporting import build_report
        return build_report(self)
