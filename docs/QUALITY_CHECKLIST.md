# Quality Checklist — Microservices Orchestrator

![Microservices Orchestrator logo](../assets/logo.svg)

![Python](https://img.shields.io/badge/Python-stdlib%20only-3776AB?logo=python&logoColor=white)
![GitHub](https://img.shields.io/badge/GitHub-repository-181717?logo=github&logoColor=white)

## Fresh clone (correct directory name)

```bash
git clone https://github.com/marbdalftah72-spec/microservices-orchestrator.git
cd microservices-orchestrator
PYTHONPATH=src python3 -m microservices_orchestrator --state /tmp/state.json demo
PYTHONPATH=src python3 examples/demo.py
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Note: the README Quick start still says
`cd project75-microservices-orchestrator`, which is the local folder
name from development; a fresh clone creates
`microservices-orchestrator`. The commands above are the verified ones.

## Verified locally (2026-12-23)

- [x] Test suite: `Ran 63 tests` — `OK`
      (`PYTHONPATH=src python3 -m unittest discover -s tests`).
- [x] Zero third-party dependencies: standard library only
      (`dataclasses`, `sqlite3`, `wsgiref`, `hashlib`, `argparse`).
- [x] README architecture table matches the modules under
      `src/microservices_orchestrator/` (registry, discovery, scheduler,
      health, load_balancer, config, deployment, scaling, networking,
      observability, alerting, quota, rbac, workflow, events,
      persistence, backup, reporting, orchestrator, api, cli).
- [x] Scope stated honestly in the README: instances are modelled,
      not containers.

## Manual checks for a reviewer

- [ ] Demo command above prints services/instances JSON and exits 0.
- [ ] `micro-orch --state state.json services` after `pip install .`
      lists the demo services.
- [ ] Canary deploy: `micro-orch --state state.json deploy orders 1.1.0 --strategy canary`.
- [ ] Report renders: `micro-orch --state state.json report --format markdown`.
- [ ] WSGI API answers `GET /health` with `{"status": "ok", ...}`
      after `micro-orch --state state.json serve --port 8765`.
