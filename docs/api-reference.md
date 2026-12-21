# API Reference

Two equivalent surfaces: the Python facade and the API-like router
(`microservices_orchestrator.api.Api`), which also adapts to WSGI
(`make_wsgi_app`, served by `micro-orch serve`).

## Router

`Api.handle(method, path, body=None, query=None) -> (status, payload_dict)`

| Method | Path | Body / notes |
|---|---|---|
| GET | `/health` | counts of services and nodes |
| GET | `/services` | `?namespace=` filter |
| POST | `/services` | service payload (see below) → 201 |
| GET | `/services/{name}` | one service |
| DELETE | `/services/{name}` | stops instances, frees capacity |
| POST | `/services/{name}/scale` | `{"replicas": n}` |
| POST | `/services/{name}/deploy` | `{"version": "1.1.0", "strategy": "canary", "canary_percent": 20}` |
| GET | `/services/{name}/instances` | instances of a service |
| GET / POST | `/nodes` | list / register a node |
| POST | `/nodes/{name}/drain` | reschedule its instances |
| GET | `/instances` | every instance |
| GET | `/discovery/{name}` | healthy endpoints |
| GET | `/catalog` | full discovery catalog |
| GET | `/report` | operational report (JSON) |
| GET | `/metrics` | counters, gauges, histogram summaries |
| GET | `/alerts` | active alerts |
| GET / POST | `/config/{key}` | read / write versioned config (`{"value": ...}`) |
| POST | `/reconcile` | converge actual → desired replicas |

Errors: `{"error": code, "message": text}` — 404 for `not_found`,
400 for validation/conflict/quota/scheduling errors.

## Service payload

```json
{
  "name": "orders", "image": "orders:1.0.0", "version": "1.0.0",
  "replicas": 3, "port": 8083, "namespace": "default",
  "labels": {"tier": "core"}, "env": {"LOG_LEVEL": "info"},
  "dependencies": ["auth", "catalog"],
  "resources": {"cpu_millicores": 250, "memory_mb": 256, "disk_mb": 512},
  "health": {"path": "/health", "interval_s": 10, "failure_threshold": 3}
}
```

Names must match `^[a-z][a-z0-9-]{0,62}$`; versions are semver-like
`MAJOR.MINOR.PATCH`; ports 1–65535; replicas 0–1000.
