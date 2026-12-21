# Design Decisions

1. **Stdlib only.** The whole platform runs anywhere Python 3.10+ runs,
   with zero install friction; `sqlite3` and `wsgiref` cover persistence
   and HTTP.
2. **Modelled instances, real control-plane logic.** Scheduling, health,
   balancing, rollout and scaling decisions are the real algorithms;
   instances are records rather than containers, which keeps the system
   deterministic and fully testable.
3. **Desired-state reconciliation.** `Service.replicas/version` is the
   source of truth; scale, deploy, drain and reconcile all converge
   actual state towards it — the same contract real orchestrators use.
4. **Append-only config.** Every write is a new version; diff and rollback
   are first-class, so configuration changes are auditable.
5. **Explicit state, one snapshot.** The entire control plane serialises
   to a single JSON document; backups add a SHA-256 checksum. No hidden
   global state anywhere.
6. **Typed errors with codes.** Validation, conflict, not-found, quota,
   scheduling, deployment and permission failures each carry a stable
   `code` that the API surface returns verbatim.
7. **Events + audit.** An in-process pub/sub bus for reactions, and a
   durable SQLite audit trail for accountability.
