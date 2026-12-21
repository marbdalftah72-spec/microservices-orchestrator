"""Command line interface: micro-orch <command> [options]"""
from __future__ import annotations
import argparse, json, os, sys
from .orchestrator import Orchestrator
from .reporting import build_report, to_markdown, to_json, to_html
from .errors import OrchestratorError

def _load(state):
    if state and os.path.exists(state):
        return Orchestrator.load_snapshot(state)
    return Orchestrator()
def _save(orch,state):
    if state: orch.save_snapshot(state)
def _print(obj):
    print(obj if isinstance(obj,str) else json.dumps(obj,indent=2,sort_keys=True))

def build_parser():
    p=argparse.ArgumentParser(prog="micro-orch",description="Microservices Orchestrator control plane")
    p.add_argument("--state",default="orchestrator-state.json",help="snapshot file for persistence")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("demo",help="seed a demo cluster and print a report")
    n=sub.add_parser("add-node"); n.add_argument("name"); n.add_argument("--cpu",type=int,default=4000); n.add_argument("--memory",type=int,default=8192); n.add_argument("--zone",default="zone-a")
    s=sub.add_parser("register"); s.add_argument("name"); s.add_argument("--image",required=True); s.add_argument("--version",default="1.0.0"); s.add_argument("--replicas",type=int,default=1); s.add_argument("--port",type=int,default=8080); s.add_argument("--namespace",default="default"); s.add_argument("--cpu",type=int,default=250); s.add_argument("--memory",type=int,default=256)
    sub.add_parser("services"); sub.add_parser("nodes"); sub.add_parser("instances"); sub.add_parser("catalog")
    sc=sub.add_parser("scale"); sc.add_argument("name"); sc.add_argument("replicas",type=int); sc.add_argument("--namespace",default="default")
    d=sub.add_parser("deploy"); d.add_argument("name"); d.add_argument("version"); d.add_argument("--strategy",default="rolling",choices=["rolling","blue_green","canary","recreate"]); d.add_argument("--namespace",default="default")
    rm=sub.add_parser("delete"); rm.add_argument("name"); rm.add_argument("--namespace",default="default")
    di=sub.add_parser("discover"); di.add_argument("name"); di.add_argument("--namespace",default="default")
    r=sub.add_parser("report"); r.add_argument("--format",default="markdown",choices=["markdown","json","html"]); r.add_argument("--output")
    sub.add_parser("reconcile"); sub.add_parser("status")
    sv=sub.add_parser("serve",help="serve the WSGI API"); sv.add_argument("--host",default="127.0.0.1"); sv.add_argument("--port",type=int,default=8765)
    return p

def seed_demo(orch):
    for i,zone in enumerate(["zone-a","zone-a","zone-b"],1):
        if not any(n.name==f"node-{i}" for n in orch.registry.list_nodes()):
            orch.add_node({"name":f"node-{i}","cpu_millicores":8000,"memory_mb":16384,"zone":zone})
    demo=[("gateway","gateway:1.0.0",3,8080,[]),("auth","auth:1.0.0",2,8081,[]),
          ("catalog","catalog:1.0.0",2,8082,["auth"]),("orders","orders:1.0.0",3,8083,["auth","catalog"]),
          ("billing","billing:1.0.0",2,8084,["orders"]),("notify","notify:1.0.0",1,8085,["orders"])]
    for name,image,replicas,port,deps in demo:
        if not orch.registry.has_service(name):
            orch.register_service({"name":name,"image":image,"replicas":replicas,"port":port,"dependencies":deps,
                                   "labels":{"tier":"core"}})
    orch.networking.add_route("api.example.com","/orders","orders")
    orch.networking.add_route("api.example.com","/","gateway")
    orch.config.set("feature-flags",{"new_checkout":True})
    return orch

def main(argv=None):
    args=build_parser().parse_args(argv)
    orch=_load(args.state)
    try:
        if args.command=="demo":
            seed_demo(orch); _print(to_markdown(build_report(orch)))
        elif args.command=="add-node":
            _print(orch.add_node({"name":args.name,"cpu_millicores":args.cpu,"memory_mb":args.memory,"zone":args.zone}).to_dict())
        elif args.command=="register":
            svc=orch.register_service({"name":args.name,"image":args.image,"version":args.version,"replicas":args.replicas,
                "port":args.port,"namespace":args.namespace,"resources":{"cpu_millicores":args.cpu,"memory_mb":args.memory,"disk_mb":512}})
            _print(svc.to_dict())
        elif args.command=="services": _print([s.to_dict() for s in orch.registry.list_services()])
        elif args.command=="nodes": _print([n.to_dict() for n in orch.registry.list_nodes()])
        elif args.command=="instances": _print([i.to_dict() for i in orch.all_instances()])
        elif args.command=="catalog": _print(orch.discovery.catalog())
        elif args.command=="scale": _print(orch.scale(args.name,args.replicas,args.namespace).to_dict())
        elif args.command=="deploy": _print(orch.deployments.deploy(args.name,args.version,args.strategy,args.namespace).to_dict())
        elif args.command=="delete": _print({"deleted":orch.delete_service(args.name,args.namespace).qualified_name()})
        elif args.command=="discover": _print({"service":args.name,"endpoints":orch.discovery.resolve(args.name,args.namespace)})
        elif args.command=="reconcile": _print({"actions":orch.reconcile()})
        elif args.command=="status": _print(build_report(orch))
        elif args.command=="report":
            report=build_report(orch)
            text={"markdown":to_markdown,"json":to_json,"html":to_html}[args.format](report)
            if args.output:
                with open(args.output,"w",encoding="utf-8") as fh: fh.write(text)
                _print({"written":args.output})
            else: _print(text)
        elif args.command=="serve":
            from wsgiref.simple_server import make_server
            from .api import make_wsgi_app
            _save(orch,args.state)
            print(f"serving on http://{args.host}:{args.port}")
            make_server(args.host,args.port,make_wsgi_app(orch)).serve_forever()
            return 0
    except OrchestratorError as exc:
        print(json.dumps({"error":exc.code,"message":str(exc)}),file=sys.stderr); return 1
    _save(orch,args.state)
    return 0
if __name__=="__main__":
    raise SystemExit(main())
