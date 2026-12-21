"""Run: PYTHONPATH=src python3 examples/demo.py"""
import sys, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"src"))
from microservices_orchestrator import Orchestrator, Api
from microservices_orchestrator.cli import seed_demo
from microservices_orchestrator.reporting import build_report, to_markdown

orch=seed_demo(Orchestrator())
print(to_markdown(build_report(orch)))
print("orders endpoints:", orch.discovery.resolve("orders"))
print("route /orders/42 ->", orch.networking.match("api.example.com","/orders/42").service)
dep=orch.deployments.deploy("orders","1.1.0","canary",canary_percent=20)
print("deployment:",dep.status,dep.from_version,"->",dep.to_version)
print("autoscale:",orch.autoscale("gateway",cpu_util=1.2))
api=Api(orch)
print("API GET /health ->",api.handle("GET","/health"))
