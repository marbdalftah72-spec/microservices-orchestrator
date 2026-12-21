# Operations Runbook

## Day-2 operations

- **Scale**: `micro-orch scale orders 6` or `POST /services/orders/scale`.
- **Deploy**: `micro-orch deploy orders 1.1.0 --strategy canary`.
  Roll back in Python: `orch.deployments.rollback(deployment_id)`.
- **Node maintenance**: drain first (`POST /nodes/node-1/drain`), confirm
  `failed: 0`, then remove/replace the node.
- **Incident — unhealthy instances**: check `GET /report` (healthy ratio,
  error rate), `orch.observability.logs.query(level="error")`, then
  `reconcile` to replace lost replicas.
- **Capacity**: `orch.scheduler.capacity_summary()` and
  `orch.scheduler.explain(service)` show why a replica cannot place.
- **Quota pressure**: `orch.quotas.usage(namespace, services)` versus the
  configured limits; raise with `set_quota` deliberately, not silently.

## Persistence and backup

State lives in the `--state` snapshot (atomic JSON write). Take a
checksum-verified backup before risky changes:

```python
from microservices_orchestrator import backup
backup.create_backup(orch, "backup.json")
backup.verify_backup("backup.json")   # {"valid": True, ...}
orch2 = backup.restore_backup("backup.json")
```

The audit log (SQLite) records who registered, scaled, deployed, drained
or deleted what: `orch.audit.query(action="service.scale")`.

## Alerting

```python
orch.alerts.add_rule("high-cpu", "cpu", 0.9, severity="critical")
orch.alerts.evaluate({"cpu": 0.95})   # fires; resolves when back under
```

## Reporting

`micro-orch report --format markdown|json|html [--output file]` renders
services, nodes, capacity, health, deployments, alerts and error rate.
