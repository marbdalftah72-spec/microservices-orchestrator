# Architecture

The orchestrator is a control plane split into single-responsibility
subsystems, composed by the `Orchestrator` facade. Subsystems never import
the facade (except `deployment`/`discovery`, which receive it by injection),
so each can be unit-tested in isolation.

## Request / lifecycle flow

1. `register_service` validates the payload (`validation`), checks the
   namespace quota (`quota`, rolling back on failure), stores the service
   (`registry`), then asks the `scheduler` to place each replica.
2. The scheduler filters ready nodes that fit the resource request and
   match required labels, scores them (spread prefers emptier nodes,
   binpack prefers fuller nodes, both penalise co-location), reserves
   capacity on the winner, and the facade creates a running `Instance`.
3. `discovery.resolve` returns healthy endpoints; `route_request` picks one
   through the `load_balancer` strategy.
4. `report_health` feeds the `health` state machine: consecutive failures
   past the threshold mark an instance unhealthy (and count a restart);
   a success past the success threshold returns it to running.
5. `deployments.deploy` builds a strategy plan (rolling / blue-green /
   canary / recreate), records every step on the `Deployment`, swaps the
   instances to the new version and can `rollback` to the previous one.
6. `autoscale` converts utilisation into a desired replica count with
   bounds and a scale-down cooldown, then applies it through `scale`.
7. `drain_node` marks a node draining and reschedules its instances
   elsewhere; `reconcile` restores desired replica counts after loss.
8. Everything emits on the `events` bus, writes to the SQLite `audit`
   log, and can be snapshotted (`persistence`) or backed up with a
   checksum (`backup`). `reporting` renders the whole state as
   JSON / Markdown / HTML.

## Invariants

- Node reserved capacity always equals the sum of its instances' requests;
  stopping an instance releases exactly what scheduling reserved.
- A service name is unique per namespace; namespaces isolate services,
  config and quotas.
- Desired state (`Service.replicas`, `Service.version`) is the source of
  truth; `reconcile` converges actual state towards it.
- Config is append-only versioned: rollback is a new version, never a rewrite.
