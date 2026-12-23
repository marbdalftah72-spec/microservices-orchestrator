# Microservices Orchestrator

A runnable, **Python standard-library-only** microservices control
plane. It models the subsystems of an orchestrator — service
registry and discovery, placement scheduling, health checking, load
balancing, versioned configuration, rolling / blue-green / canary
deployments with rollback, horizontal autoscaling, ingress routing and
network policies, metrics / logs / traces, alerting, namespace quotas,
role-based access control, DAG workflows, snapshot persistence with an
SQLite audit log, checksum-verified backups, and JSON / Markdown / HTML
operational reporting — behind both a CLI and an API-like router
(plus a stdlib WSGI app you can serve for real).

No third-party packages. No network access needed to run the demo or tests.

## Quick start

```bash
cd project75-microservices-orchestrator
PYTHONPATH=src python3 -m microservices_orchestrator --state /tmp/state.json demo
PYTHONPATH=src python3 examples/demo.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Or install it (still zero dependencies):

```bash
pip install .
micro-orch --state state.json demo
micro-orch --state state.json services
micro-orch --state state.json scale gateway 5
micro-orch --state state.json deploy orders 1.1.0 --strategy canary
micro-orch --state state.json discover orders
micro-orch --state state.json report --format markdown
micro-orch --state state.json serve --port 8765   # WSGI JSON API
```

## Python API

```python
from microservices_orchestrator import Orchestrator, Api

orch = Orchestrator(scheduler_strategy="spread", lb_strategy="round_robin")
orch.add_node({"name": "node-1", "cpu_millicores": 8000, "memory_mb": 16384, "zone": "zone-a"})
orch.add_node({"name": "node-2", "cpu_millicores": 8000, "memory_mb": 16384, "zone": "zone-b"})
orch.register_service({"name": "orders", "image": "orders:1.0.0", "replicas": 3,
                       "port": 8083, "dependencies": ["auth"],
                       "resources": {"cpu_millicores": 250, "memory_mb": 256, "disk_mb": 512}})

orch.discovery.resolve("orders")              # healthy endpoints
orch.route_request("orders", client_key="u1") # load-balanced instance
orch.deployments.deploy("orders", "1.1.0", "canary", canary_percent=20)
orch.autoscale("orders", cpu_util=1.2)        # scale decision + apply
orch.config.set("feature-flags", {"new_checkout": True})
orch.save_snapshot("state.json")              # atomic JSON persistence

api = Api(orch)
api.handle("GET", "/health")                  # (200, {"status": "ok", ...})
api.handle("POST", "/services/orders/scale", {"replicas": 5})
```

## Architecture

| Module | Responsibility |
|---|---|
| `models` | Service, Node, Instance, Deployment, Resources, HealthCheck |
| `validation` | Every public input validated (names, versions, ports, resources…) |
| `registry` | Services + nodes, namespaces, labels |
| `discovery` | Endpoint resolution, catalog, dependency graph, cycle detection |
| `scheduler` | Filter + score placement: spread / binpack, anti-affinity, explain |
| `health` | Failure/success thresholds, heartbeats, stale detection |
| `load_balancer` | Round-robin, least-connections, weighted, consistent-hash, random |
| `config` | Versioned config with history, diff and rollback |
| `deployment` | Rolling, blue/green, canary, recreate plans + execution + rollback |
| `scaling` | Autoscaler: target utilisation, bounds, scale-down cooldown, forecast |
| `networking` | Ingress routes (longest-prefix), network policies, rate limits |
| `observability` | Counters/gauges/histograms, structured logs, traces, Prometheus text |
| `alerting` | Threshold rules, firing/resolved lifecycle, acknowledgement |
| `quota` | Per-namespace service/replica/CPU/memory admission control |
| `rbac` | viewer / operator / admin roles |
| `workflow` | DAG pipelines with retries and cycle detection |
| `events` | Pub/sub event bus with history |
| `persistence` | Atomic JSON snapshots + SQLite audit log |
| `backup` | Checksum-verified backup / verify / restore |
| `reporting` | JSON, Markdown and HTML operational reports |
| `orchestrator` | Facade: scale, drain, reconcile, autoscale, snapshot |
| `api` | API-like router + WSGI application |
| `cli` | `micro-orch` command line |

See `docs/` for the architecture guide, API reference, operations runbook
and design decisions.

## API-like interface

`GET /health` · `GET|POST /services` · `GET|DELETE /services/{name}` ·
`POST /services/{name}/scale` · `POST /services/{name}/deploy` ·
`GET /services/{name}/instances` · `GET|POST /nodes` ·
`POST /nodes/{name}/drain` · `GET /instances` · `GET /discovery/{name}` ·
`GET /catalog` · `GET /report` · `GET /metrics` · `GET /alerts` ·
`GET|POST /config/{key}` · `POST /reconcile`

Errors are JSON: `{"error": "<code>", "message": "..."}` with 400/404 status.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

60+ tests cover validation, registry/scheduling, discovery, every load
balancing strategy, health thresholds, all deployment strategies and
rollback, autoscaling math and cooldown, config versioning/diff, routing
and policies, quotas, RBAC, metrics/logs/traces, alerts, events, workflows
(including retries and cycles), snapshot/backup round-trips, the audit log,
the API router, the WSGI app, reporting formats and the CLI end to end.

## Design notes

- **Stdlib only** — dataclasses, `sqlite3`, `wsgiref`, `hashlib`, `argparse`.
- **Deterministic core** — scheduling, balancing and scaling are pure
  decisions over explicit state, so they are unit-testable without a cluster.
- **State is explicit** — the whole control plane snapshots to one JSON
  document and restores from it; backups carry a SHA-256 checksum.
- Instances are modelled, not containers: this is the control-plane brain
  (placement, health, traffic, rollout), runnable anywhere Python runs.

## License

MIT — see [LICENSE](LICENSE).

## Author

Ammar, AI Engineer.

---

## 🖼️ Project Snapshot

![Microservices Orchestrator cover](https://capsule-render.vercel.app/api?type=waving&color=0:0f2027,50:203a43,100:2c5364&height=160&section=header&text=Microservices&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Microservices Orchestrator repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=microservices-orchestrator&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [💼 LinkedIn](https://www.linkedin.com/in/ammar-abdelfttah-4279b0325/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)

---

## Visual Identity and Quality

![Microservices Orchestrator logo](assets/logo.svg)

![Python](https://img.shields.io/badge/Python-stdlib%20only-3776AB?logo=python&logoColor=white)
![GitHub](https://img.shields.io/badge/GitHub-repository-181717?logo=github&logoColor=white)
![LinkedIn](https://img.shields.io/badge/LinkedIn-Ammar%20Abdelfattah-0A66C2?logo=linkedin&logoColor=white)

- [Visual identity](docs/VISUAL_IDENTITY.md) — logo, palette, asset sizes.
- [Quality checklist](docs/QUALITY_CHECKLIST.md) — fresh-clone commands
  and the verified test run (63 tests).
