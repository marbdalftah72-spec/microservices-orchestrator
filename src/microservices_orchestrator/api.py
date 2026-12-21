"""API-like interface: a framework-free router plus a WSGI application.

Routes (JSON in / JSON out):
  GET    /health                 GET    /services
  POST   /services               GET    /services/{name}
  DELETE /services/{name}        POST   /services/{name}/scale
  POST   /services/{name}/deploy POST   /nodes
  GET    /nodes                  GET    /instances
  GET    /discovery/{name}       GET    /report
  GET    /metrics                GET    /alerts
  POST   /config/{key}           GET    /config/{key}
"""
from __future__ import annotations
import json
from .errors import OrchestratorError, NotFoundError

class Api:
    def __init__(self,orchestrator): self.orch=orchestrator
    def handle(self,method,path,body=None,query=None):
        method=method.upper(); parts=[p for p in path.split("/") if p]; body=body or {}; query=query or {}
        try:
            return self._dispatch(method,parts,body,query)
        except NotFoundError as e:
            return 404,{"error":e.code,"message":str(e)}
        except OrchestratorError as e:
            return 400,{"error":e.code,"message":str(e)}
        except (KeyError,TypeError,ValueError) as e:
            return 400,{"error":"bad_request","message":str(e)}
    def _dispatch(self,method,parts,body,query):
        o=self.orch; ns=query.get("namespace","default")
        if parts==["health"] and method=="GET":
            return 200,{"status":"ok","services":len(o.registry.list_services()),"nodes":len(o.registry.list_nodes())}
        if parts==["services"] and method=="GET":
            return 200,{"services":[s.to_dict() for s in o.registry.list_services(namespace=query.get("namespace"))]}
        if parts==["services"] and method=="POST":
            svc=o.register_service(body); return 201,svc.to_dict()
        if len(parts)==2 and parts[0]=="services" and method=="GET":
            return 200,o.registry.get_service(parts[1],ns).to_dict()
        if len(parts)==2 and parts[0]=="services" and method=="DELETE":
            o.delete_service(parts[1],ns); return 200,{"deleted":parts[1]}
        if len(parts)==3 and parts[0]=="services" and parts[2]=="scale" and method=="POST":
            svc=o.scale(parts[1],int(body["replicas"]),ns); return 200,{"service":svc.qualified_name(),"replicas":svc.replicas}
        if len(parts)==3 and parts[0]=="services" and parts[2]=="deploy" and method=="POST":
            dep=o.deployments.deploy(parts[1],body["version"],body.get("strategy","rolling"),ns,body.get("canary_percent",10))
            return 200,dep.to_dict()
        if len(parts)==3 and parts[0]=="services" and parts[2]=="instances" and method=="GET":
            return 200,{"instances":[i.to_dict() for i in o.instances_for(parts[1],ns)]}
        if parts==["nodes"] and method=="GET":
            return 200,{"nodes":[n.to_dict() for n in o.registry.list_nodes()]}
        if parts==["nodes"] and method=="POST":
            return 201,o.add_node(body).to_dict()
        if len(parts)==3 and parts[0]=="nodes" and parts[2]=="drain" and method=="POST":
            return 200,o.drain_node(parts[1])
        if parts==["instances"] and method=="GET":
            return 200,{"instances":[i.to_dict() for i in o.all_instances()]}
        if len(parts)==2 and parts[0]=="discovery" and method=="GET":
            return 200,{"service":parts[1],"endpoints":o.discovery.resolve(parts[1],ns)}
        if parts==["catalog"] and method=="GET":
            return 200,o.discovery.catalog()
        if parts==["report"] and method=="GET":
            from .reporting import build_report
            return 200,build_report(o)
        if parts==["metrics"] and method=="GET":
            return 200,o.observability.metrics.snapshot()
        if parts==["alerts"] and method=="GET":
            return 200,{"alerts":o.alerts.list_active()}
        if len(parts)==2 and parts[0]=="config" and method=="POST":
            version=o.config.set(parts[1],body.get("value"),ns); return 200,{"key":parts[1],"version":version}
        if len(parts)==2 and parts[0]=="config" and method=="GET":
            return 200,{"key":parts[1],"value":o.config.require(parts[1],ns)}
        if parts==["reconcile"] and method=="POST":
            return 200,{"actions":o.reconcile()}
        return 404,{"error":"not_found","message":f"no route {method} /{'/'.join(parts)}"}
    # WSGI adapter (stdlib wsgiref compatible)
    def wsgi(self,environ,start_response):
        length=int(environ.get("CONTENT_LENGTH") or 0)
        raw=environ["wsgi.input"].read(length) if length else b""
        body=json.loads(raw.decode() or "{}") if raw else {}
        from urllib.parse import parse_qs
        query={k:v[0] for k,v in parse_qs(environ.get("QUERY_STRING","")).items()}
        status,payload=self.handle(environ["REQUEST_METHOD"],environ["PATH_INFO"],body,query)
        data=json.dumps(payload).encode()
        start_response(f"{status} {'OK' if status<400 else 'Error'}",
                       [("Content-Type","application/json"),("Content-Length",str(len(data)))])
        return [data]
def make_wsgi_app(orchestrator):
    return Api(orchestrator).wsgi
