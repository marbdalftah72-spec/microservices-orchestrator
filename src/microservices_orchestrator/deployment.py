"""Deployment strategies: rolling, blue/green, canary, recreate, rollback."""
from __future__ import annotations
import math
from .models import Deployment
from .validation import validate_version, validate_percentage, require
from .errors import DeploymentError, NotFoundError
class DeploymentManager:
    def __init__(self,orchestrator):
        self.orch=orchestrator; self.deployments={}
    def plan(self,service_name,to_version,strategy="rolling",namespace="default",canary_percent=10):
        svc=self.orch.registry.get_service(service_name,namespace)
        validate_version(to_version); require(strategy in ("rolling","blue_green","canary","recreate"),f"unknown strategy {strategy}")
        if strategy=="canary": validate_percentage(canary_percent,"canary_percent")
        steps=[]
        if strategy=="rolling":
            batch=max(1,math.ceil(svc.replicas/3))
            steps=[f"replace {batch} instance(s) at a time until {svc.replicas} run {to_version}","verify health after each batch"]
        elif strategy=="blue_green":
            steps=[f"start {svc.replicas} green instance(s) on {to_version}","health-check green","switch traffic to green","stop blue"]
        elif strategy=="canary":
            n=max(1,round(svc.replicas*canary_percent/100)) if svc.replicas else 1
            steps=[f"start {n} canary instance(s) on {to_version}",f"route {canary_percent}% of traffic","compare error rates","promote or roll back"]
        else:
            steps=["stop all instances",f"start {svc.replicas} instance(s) on {to_version}"]
        return {"service":svc.qualified_name(),"from":svc.version,"to":to_version,"strategy":strategy,"steps":steps}
    def deploy(self,service_name,to_version,strategy="rolling",namespace="default",canary_percent=10):
        svc=self.orch.registry.get_service(service_name,namespace)
        plan=self.plan(service_name,to_version,strategy,namespace,canary_percent)
        dep=Deployment(service_name=service_name,from_version=svc.version,to_version=to_version,strategy=strategy,namespace=namespace,status="in_progress")
        dep.record(f"deployment started ({strategy})")
        for step in plan["steps"]: dep.record(step)
        # execute: swap instances to the new version
        self.orch._replace_instances(svc,to_version)
        svc.version=to_version; dep.status="completed"; dep.progress=100; dep.record("deployment completed")
        self.deployments[dep.id]=dep
        self.orch.events.publish("deployment.completed",{"deployment":dep.id,"service":svc.qualified_name(),"version":to_version})
        return dep
    def rollback(self,deployment_id):
        dep=self.deployments.get(deployment_id)
        if not dep: raise NotFoundError(f"deployment not found: {deployment_id}")
        if dep.status!="completed": raise DeploymentError("only a completed deployment can roll back")
        svc=self.orch.registry.get_service(dep.service_name,dep.namespace)
        self.orch._replace_instances(svc,dep.from_version); svc.version=dep.from_version
        dep.status="rolled_back"; dep.record(f"rolled back to {dep.from_version}")
        self.orch.events.publish("deployment.rolled_back",{"deployment":dep.id})
        return dep
    def list_deployments(self,service_name=None):
        out=list(self.deployments.values())
        if service_name: out=[d for d in out if d.service_name==service_name]
        return sorted(out,key=lambda d:d.created_at)
    def get(self,deployment_id):
        if deployment_id not in self.deployments: raise NotFoundError(f"deployment not found: {deployment_id}")
        return self.deployments[deployment_id]
