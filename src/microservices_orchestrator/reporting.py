"""Operational reports in JSON, Markdown and HTML."""
from __future__ import annotations
import html, json, time
def build_report(orch):
    services=[]
    for svc in orch.registry.list_services():
        insts=orch.instances_for(svc.name,svc.namespace)
        services.append({"service":svc.qualified_name(),"version":svc.version,"desired":svc.replicas,
            "running":sum(1 for i in insts if i.status=="running"),"total_instances":len(insts),
            "dependencies":svc.dependencies})
    nodes=[{"node":n.name,"zone":n.zone,"status":n.status,"utilization":n.utilization()} for n in orch.registry.list_nodes()]
    return {"generated_at":time.time(),"services":services,"nodes":nodes,
            "capacity":orch.scheduler.capacity_summary(),
            "health":orch.health.summary(orch.all_instances()),
            "deployments":len(orch.deployments.list_deployments()),
            "alerts":orch.alerts.list_active(),
            "error_rate":orch.observability.logs.error_rate()}
def to_json(report): return json.dumps(report,indent=2,sort_keys=True)
def to_markdown(report):
    lines=["# Microservices Orchestrator Report","",
           f"- Services: {len(report['services'])}",f"- Nodes: {len(report['nodes'])}",
           f"- Healthy ratio: {report['health']['healthy_ratio']}",f"- Error rate: {report['error_rate']}","",
           "## Services","","| Service | Version | Desired | Running |","|---|---|---:|---:|"]
    for s in report["services"]:
        lines.append(f"| {s['service']} | {s['version']} | {s['desired']} | {s['running']} |")
    lines+=["","## Nodes","","| Node | Zone | Status | CPU | Memory |","|---|---|---|---:|---:|"]
    for n in report["nodes"]:
        lines.append(f"| {n['node']} | {n['zone']} | {n['status']} | {n['utilization']['cpu']} | {n['utilization']['memory']} |")
    return "\n".join(lines)+"\n"
def to_html(report):
    rows="".join(f"<tr><td>{html.escape(s['service'])}</td><td>{html.escape(s['version'])}</td><td>{s['desired']}</td><td>{s['running']}</td></tr>" for s in report["services"])
    return ("<!doctype html><html><head><meta charset='utf-8'><title>Orchestrator Report</title></head><body>"
            f"<h1>Microservices Orchestrator Report</h1><p>Healthy ratio: {report['health']['healthy_ratio']}</p>"
            f"<table><tr><th>Service</th><th>Version</th><th>Desired</th><th>Running</th></tr>{rows}</table></body></html>")
