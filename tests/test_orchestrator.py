import sys, pathlib, unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"src"))

from microservices_orchestrator import Orchestrator, Api
from microservices_orchestrator.errors import ValidationError, ConflictError, NotFoundError, QuotaExceeded, PermissionDenied, SchedulingError
from microservices_orchestrator.validation import validate_name, validate_version, validate_port
from microservices_orchestrator.scaling import Autoscaler
from microservices_orchestrator.load_balancer import LoadBalancer
from microservices_orchestrator.workflow import Workflow
from microservices_orchestrator import backup
import tempfile, os, json

def make():
    o=Orchestrator()
    o.add_node({"name":"node-1","cpu_millicores":8000,"memory_mb":16384,"zone":"zone-a","labels":{"ssd":"true"}})
    o.add_node({"name":"node-2","cpu_millicores":8000,"memory_mb":16384,"zone":"zone-b"})
    return o
def svc(o,name="api",replicas=2,**kw):
    payload={"name":name,"image":f"{name}:1.0.0","replicas":replicas,"port":8080}
    payload.update(kw); return o.register_service(payload)

class TestValidation(unittest.TestCase):
    def test_name_ok(self): self.assertEqual(validate_name("my-svc-1"),"my-svc-1")
    def test_name_bad(self):
        with self.assertRaises(ValidationError): validate_name("Bad_Name")
    def test_version(self):
        self.assertEqual(validate_version("1.2.3"),"1.2.3")
        with self.assertRaises(ValidationError): validate_version("v1")
    def test_port(self):
        with self.assertRaises(ValidationError): validate_port(70000)
    def test_service_missing_image(self):
        o=make()
        with self.assertRaises(ValidationError): o.register_service({"name":"x"})
    def test_self_dependency(self):
        o=make()
        with self.assertRaises(ValidationError): svc(o,"loop",dependencies=["loop"])

class TestRegistryScheduler(unittest.TestCase):
    def test_register_and_instances(self):
        o=make(); s=svc(o); self.assertEqual(len(o.instances_for("api")),2)
        self.assertTrue(all(i.status=="running" for i in o.instances_for("api")))
    def test_duplicate_conflict(self):
        o=make(); svc(o)
        with self.assertRaises(ConflictError): svc(o)
    def test_not_found(self):
        o=make()
        with self.assertRaises(NotFoundError): o.registry.get_service("ghost")
    def test_namespaces_isolated(self):
        o=make(); svc(o,"api",namespace="prod"); svc(o,"api",namespace="staging")
        self.assertEqual(len(o.registry.list_services()),2)
        self.assertEqual(o.registry.namespaces(),["prod","staging"])
    def test_node_capacity_reserved(self):
        o=make(); svc(o,replicas=4)
        used=sum(n.used_cpu for n in o.registry.list_nodes()); self.assertEqual(used,1000)
    def test_scale_up_down(self):
        o=make(); svc(o,replicas=1); o.scale("api",5); self.assertEqual(len(o.instances_for("api")),5)
        o.scale("api",2); self.assertEqual(len(o.instances_for("api")),2)
        self.assertEqual(o.registry.get_service("api").replicas,2)
    def test_scale_to_zero(self):
        o=make(); svc(o); o.scale("api",0); self.assertEqual(o.instances_for("api"),[])
    def test_delete_frees_capacity(self):
        o=make(); svc(o,replicas=4); o.delete_service("api")
        self.assertEqual(sum(n.used_cpu for n in o.registry.list_nodes()),0)
    def test_scheduler_explain(self):
        o=make(); s=svc(o); rows=o.scheduler.explain(s)
        self.assertEqual(len(rows),2); self.assertTrue(all(r["fits"] for r in rows))
    def test_scheduler_no_capacity(self):
        o=Orchestrator(); o.add_node({"name":"tiny","cpu_millicores":100,"memory_mb":128})
        s=o.register_service({"name":"big","image":"big:1.0.0","replicas":0,
            "resources":{"cpu_millicores":500,"memory_mb":512,"disk_mb":512}})
        with self.assertRaises(SchedulingError): o.scheduler.schedule(s,1)
    def test_binpack_strategy(self):
        o=Orchestrator(scheduler_strategy="binpack")
        o.add_node({"name":"n1","cpu_millicores":8000,"memory_mb":16384})
        o.add_node({"name":"n2","cpu_millicores":8000,"memory_mb":16384})
        svc(o,replicas=3); self.assertEqual(len(o.instances_for("api")),3)
    def test_drain_node_moves_instances(self):
        o=make(); svc(o,replicas=4)
        target=o.instances_for("api")[0]
        node_name=[n.name for n in o.registry.list_nodes() if n.id==target.node_id][0]
        result=o.drain_node(node_name)
        self.assertGreaterEqual(result["moved"],1); self.assertEqual(len(o.instances_for("api")),4)
    def test_reconcile_restores(self):
        o=make(); svc(o,replicas=3)
        inst=o.instances_for("api")[0]; o._stop_instance(inst)
        actions=o.reconcile(); self.assertEqual(len(o.instances_for("api")),3); self.assertTrue(actions)
    def test_labels_filter(self):
        o=make(); svc(o,"a",labels={"tier":"core"}); svc(o,"b",labels={"tier":"edge"})
        self.assertEqual([s.name for s in o.registry.list_services(label=("tier","core"))],["a"])

class TestDiscoveryLBHealth(unittest.TestCase):
    def test_discovery_endpoints(self):
        o=make(); svc(o,replicas=3)
        eps=o.discovery.resolve("api"); self.assertEqual(len(eps),3); self.assertTrue(eps[0].startswith("http://"))
    def test_catalog(self):
        o=make(); svc(o); cat=o.discovery.catalog()
        self.assertEqual(cat["default/api"]["healthy"],2)
    def test_transitive_deps(self):
        o=make(); svc(o,"db",replicas=1); svc(o,"cache",replicas=1,dependencies=["db"])
        svc(o,"api",replicas=1,dependencies=["cache"])
        self.assertEqual(set(o.discovery.transitive_dependencies("api")),{"cache","db"})
    def test_cycle_detection(self):
        o=make(); svc(o,"a",replicas=0,dependencies=["b"]); svc(o,"b",replicas=0,dependencies=["a"])
        self.assertTrue(o.discovery.find_cycles())
    def test_round_robin(self):
        o=make(); svc(o,replicas=2)
        picks=[o.route_request("api").id for _ in range(4)]
        self.assertEqual(picks[0],picks[2]); self.assertNotEqual(picks[0],picks[1])
    def test_least_connections(self):
        o=make(); svc(o,replicas=2); o.lb=LoadBalancer("least_connections")
        first=o.route_request("api"); second=o.route_request("api")
        self.assertNotEqual(first.id,second.id)
    def test_consistent_hash_stable(self):
        o=make(); svc(o,replicas=3); o.lb=LoadBalancer("consistent_hash")
        self.assertEqual(o.route_request("api",client_key="u1").id,o.route_request("api",client_key="u1").id)
    def test_weighted_distribution(self):
        o=make(); svc(o,replicas=2); o.lb=LoadBalancer("weighted")
        insts=o.instances_for("api"); insts[0].weight=3; insts[1].weight=1
        dist=o.lb.distribution("default/api",insts,requests=100)
        self.assertEqual(dist[insts[0].id],75)
    def test_health_failure_threshold(self):
        o=make(); svc(o,replicas=1); inst=o.instances_for("api")[0]
        o.report_health(inst.id,False); o.report_health(inst.id,False)
        self.assertEqual(inst.status,"running")
        o.report_health(inst.id,False); self.assertEqual(inst.status,"unhealthy")
        o.report_health(inst.id,True); self.assertEqual(inst.status,"running")
    def test_health_summary(self):
        o=make(); svc(o,replicas=2)
        s=o.health.summary(o.all_instances()); self.assertEqual(s["healthy_ratio"],1.0)
    def test_no_healthy_raises(self):
        o=make(); svc(o,replicas=1)
        for i in o.instances_for("api"): i.status="unhealthy"
        with self.assertRaises(NotFoundError): o.route_request("api")

class TestDeploymentScaling(unittest.TestCase):
    def test_rolling_deploy(self):
        o=make(); svc(o,replicas=3)
        dep=o.deployments.deploy("api","2.0.0","rolling")
        self.assertEqual(dep.status,"completed"); self.assertEqual(o.registry.get_service("api").version,"2.0.0")
        self.assertTrue(all(i.version=="2.0.0" for i in o.instances_for("api")))
    def test_blue_green_and_canary_plans(self):
        o=make(); svc(o)
        self.assertIn("switch traffic", " ".join(o.deployments.plan("api","2.0.0","blue_green")["steps"]))
        self.assertIn("canary", " ".join(o.deployments.plan("api","2.0.0","canary",canary_percent=20)["steps"]))
    def test_rollback(self):
        o=make(); svc(o)
        dep=o.deployments.deploy("api","2.0.0")
        o.deployments.rollback(dep.id)
        self.assertEqual(o.registry.get_service("api").version,"1.0.0"); self.assertEqual(dep.status,"rolled_back")
    def test_autoscaler_math(self):
        a=Autoscaler(min_replicas=1,max_replicas=10,target_cpu=0.5)
        self.assertEqual(a.desired(4,1.0),8); self.assertEqual(a.desired(4,0.1),1)
        self.assertEqual(a.desired(9,1.0),10)
    def test_autoscale_applies(self):
        o=make(); svc(o,replicas=2)
        d=o.autoscale("api",cpu_util=1.4)
        self.assertEqual(d["action"],"scale_up"); self.assertGreater(o.registry.get_service("api").replicas,2)
    def test_autoscale_cooldown(self):
        a=Autoscaler(cooldown_s=300)
        d=a.evaluate("api",10,0.05,now=1000,last_action_at=900)
        self.assertEqual(d["action"],"cooldown")

class TestConfigNetworkingPolicy(unittest.TestCase):
    def test_config_versions_and_rollback(self):
        o=make(); o.config.set("flags",{"a":1}); o.config.set("flags",{"a":2,"b":3})
        self.assertEqual(o.config.get("flags"),{"a":2,"b":3})
        o.config.rollback("flags",1); self.assertEqual(o.config.get("flags"),{"a":1})
    def test_config_diff(self):
        o=make(); o.config.set("k",{"a":1,"x":9}); o.config.set("k",{"a":2,"b":3})
        d=o.config.diff("k",1,2)
        self.assertEqual(d["added"],{"b":3}); self.assertEqual(d["removed"],{"x":9})
        self.assertEqual(d["changed"]["a"]["to"],2)
    def test_routes_longest_prefix(self):
        o=make(); o.networking.add_route("h.example.com","/","gateway")
        o.networking.add_route("h.example.com","/orders","orders")
        self.assertEqual(o.networking.match("h.example.com","/orders/42").service,"orders")
        self.assertEqual(o.networking.match("h.example.com","/other").service,"gateway")
        self.assertIsNone(o.networking.match("nope.example.com","/orders"))
    def test_network_policy(self):
        o=make(); o.networking.set_policy("db",allow_from=["api"])
        self.assertTrue(o.networking.can_communicate("api","db"))
        self.assertFalse(o.networking.can_communicate("web","db"))
    def test_rate_limit(self):
        o=make(); o.networking.set_rate_limit("api",100)
        self.assertTrue(o.networking.check_rate("api",100)); self.assertFalse(o.networking.check_rate("api",101))
    def test_traffic_split(self):
        o=make(); self.assertEqual(o.networking.traffic_split("api",25),{"stable":75.0,"canary":25.0,"service":"api"})
    def test_quota_exceeded(self):
        o=make(); o.quotas.set_quota("default",max_services=1)
        svc(o,"one",replicas=1)
        with self.assertRaises(QuotaExceeded): svc(o,"two",replicas=1)
        self.assertEqual(len(o.registry.list_services()),1)  # rolled back
    def test_quota_usage(self):
        o=make(); svc(o,replicas=2); u=o.quotas.usage("default",o.registry.list_services())
        self.assertEqual(u["replicas"],2); self.assertEqual(u["cpu_millicores"],500)
    def test_rbac(self):
        o=make(); o.access.assign("alice","operator"); o.access.assign("bob","viewer")
        self.assertTrue(o.access.can("alice","deploy")); self.assertFalse(o.access.can("bob","deploy"))
        with self.assertRaises(PermissionDenied): o.access.require("bob","delete")
        o.access.assign("bob","admin"); self.assertTrue(o.access.can("bob","delete"))

class TestObservabilityAlertsEvents(unittest.TestCase):
    def test_metrics_and_histogram(self):
        o=make()
        for ms in (10,20,30,40,1000): o.observability.record_request("api",ms)
        s=o.observability.metrics.summary("http_latency_ms",{"service":"api"})
        self.assertEqual(s["count"],5); self.assertEqual(s["max"],1000.0)
        self.assertIn("http_requests_total",o.observability.metrics.prometheus_text())
    def test_logs_and_error_rate(self):
        o=make(); o.observability.logs.log("info","started",service="api")
        o.observability.record_request("api",5,status=500)
        self.assertEqual(len(o.observability.logs.query(level="error")),1)
        self.assertGreater(o.observability.logs.error_rate(),0)
    def test_tracer(self):
        o=make(); o.observability.tracer.span("t1","GET /","api",12)
        o.observability.tracer.span("t1","query","db",40)
        self.assertEqual(len(o.observability.tracer.trace("t1")),2)
        self.assertEqual(o.observability.tracer.slowest(1)[0]["service"],"db")
    def test_alerts_fire_and_resolve(self):
        o=make(); o.alerts.add_rule("high-cpu","cpu",0.9,severity="critical")
        firing=o.alerts.evaluate({"cpu":0.95}); self.assertEqual(len(firing),1)
        self.assertEqual(len(o.alerts.list_active()),1)
        o.alerts.evaluate({"cpu":0.2}); self.assertEqual(o.alerts.list_active(),[])
    def test_events(self):
        o=make(); seen=[]; o.events.subscribe("service.registered",seen.append)
        svc(o); self.assertEqual(len(seen),1)
        self.assertTrue(o.events.recent("service.registered"))

class TestWorkflowPersistenceApiCli(unittest.TestCase):
    def test_workflow_order_and_run(self):
        wf=Workflow("release")
        wf.add_step("build",lambda c,r:"built")
        wf.add_step("test",lambda c,r:"tested",depends_on=["build"])
        wf.add_step("ship",lambda c,r:"shipped",depends_on=["test"])
        self.assertEqual(wf.order(),["build","test","ship"])
        self.assertEqual(wf.run()["status"],"succeeded")
    def test_workflow_retry_and_failure(self):
        calls={"n":0}
        def flaky(c,r):
            calls["n"]+=1
            if calls["n"]<3: raise RuntimeError("boom")
            return "ok"
        wf=Workflow("w"); wf.add_step("flaky",flaky,retries=3)
        self.assertEqual(wf.run()["steps"]["flaky"]["attempts"],3)
        wf2=Workflow("w2"); wf2.add_step("bad",lambda c,r:(_ for _ in ()).throw(ValueError("no")))
        self.assertEqual(wf2.run()["status"],"failed")
    def test_workflow_cycle(self):
        wf=Workflow("c"); wf.add_step("a",lambda c,r:1,depends_on=["b"]); wf.add_step("b",lambda c,r:1,depends_on=["a"])
        with self.assertRaises(ValidationError): wf.order()
    def test_snapshot_roundtrip(self):
        o=make(); svc(o,replicas=3); o.config.set("flags",{"x":True})
        with tempfile.TemporaryDirectory() as d:
            path=os.path.join(d,"state.json"); o.save_snapshot(path)
            o2=Orchestrator.load_snapshot(path)
            self.assertEqual(len(o2.instances_for("api")),3)
            self.assertEqual(o2.config.get("flags"),{"x":True})
    def test_backup_verify_restore(self):
        o=make(); svc(o)
        with tempfile.TemporaryDirectory() as d:
            path=os.path.join(d,"backup.json"); info=backup.create_backup(o,path)
            self.assertTrue(backup.verify_backup(path)["valid"])
            self.assertEqual(info["services"],1)
            restored=backup.restore_backup(path)
            self.assertEqual(len(restored.registry.list_services()),1)
    def test_audit_log(self):
        o=make(); svc(o)
        rows=o.audit.query(action="service.register")
        self.assertEqual(len(rows),1); self.assertGreaterEqual(o.audit.count(),3)
    def test_api_flow(self):
        o=make(); api=Api(o)
        code,body=api.handle("POST","/services",{"name":"api","image":"api:1.0.0","replicas":2})
        self.assertEqual(code,201)
        code,body=api.handle("GET","/discovery/api"); self.assertEqual(len(body["endpoints"]),2)
        code,body=api.handle("POST","/services/api/scale",{"replicas":4}); self.assertEqual(body["replicas"],4)
        code,body=api.handle("POST","/services/api/deploy",{"version":"2.0.0","strategy":"canary"})
        self.assertEqual(code,200); self.assertEqual(body["to_version"],"2.0.0")
        code,body=api.handle("GET","/services/ghost"); self.assertEqual(code,404)
        code,body=api.handle("GET","/report"); self.assertEqual(code,200)
        code,body=api.handle("GET","/health"); self.assertEqual(body["status"],"ok")
    def test_api_config(self):
        o=make(); api=Api(o)
        api.handle("POST","/config/flags",{"value":{"a":1}})
        code,body=api.handle("GET","/config/flags"); self.assertEqual(body["value"],{"a":1})
    def test_wsgi_app(self):
        import io
        o=make(); svc(o); app=Api(o).wsgi
        captured={}
        env={"REQUEST_METHOD":"GET","PATH_INFO":"/health","QUERY_STRING":"","CONTENT_LENGTH":"0","wsgi.input":io.BytesIO(b"")}
        data=b"".join(app(env,lambda s,h:captured.update(status=s)))
        self.assertTrue(captured["status"].startswith("200"))
        self.assertEqual(json.loads(data)["status"],"ok")
    def test_reporting_formats(self):
        from microservices_orchestrator.reporting import build_report,to_markdown,to_html,to_json
        o=make(); svc(o); report=build_report(o)
        self.assertIn("| default/api |",to_markdown(report))
        self.assertIn("<table>",to_html(report))
        self.assertEqual(json.loads(to_json(report))["services"][0]["service"],"default/api")
    def test_cli_demo_and_state(self):
        from microservices_orchestrator.cli import main
        with tempfile.TemporaryDirectory() as d:
            state=os.path.join(d,"state.json")
            self.assertEqual(main(["--state",state,"demo"]),0)
            self.assertEqual(main(["--state",state,"services"]),0)
            self.assertEqual(main(["--state",state,"scale","gateway","5"]),0)
            self.assertEqual(main(["--state",state,"report","--format","json"]),0)
            o=Orchestrator.load_snapshot(state)
            self.assertEqual(o.registry.get_service("gateway").replicas,5)
    def test_cli_error_code(self):
        from microservices_orchestrator.cli import main
        with tempfile.TemporaryDirectory() as d:
            state=os.path.join(d,"state.json")
            self.assertEqual(main(["--state",state,"discover","ghost"]),1)

if __name__=="__main__":
    unittest.main()
