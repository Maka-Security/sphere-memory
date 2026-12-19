# AGENTS.md — sphere-memory

This repository is an **isolated, stdlib-only research sandbox** for geometric, chain-backed cognitive memory.

**Public mirror:** [Maka-Security/sphere-memory](https://github.com/Maka-Security/sphere-memory) — release line on branch `public` (see `docs/PUBLIC_BRANCH.md`).

## Hard rules

1. **Zero external runtime dependencies:** keep `src/sphere_memory/` strictly Python 3.11+ standard library.
2. **Never import `redworkflow` or customer data:** all experiments must run on synthetic or public-domain data only.
3. **Hard caps on every experiment:** always set explicit `max_nodes` and `max_depth` limits so fracturing experiments cannot exhaust host RAM.
4. **Immutable history:** never mutate a previously recorded node coordinate in place. Model learning, drift, and reinforcement as appended hash-chained delta events.
5. **Record every measured outcome:** write benchmark results (including failures and regressions) under `docs/findings/`.
