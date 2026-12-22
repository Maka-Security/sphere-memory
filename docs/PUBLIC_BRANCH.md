# Public branch (`public`)

**Canonical open mirror:** [github.com/Maka-Security/sphere-memory](https://github.com/Maka-Security/sphere-memory) (branch `public`).

The **`public`** branch is the line intended for open publication under the **Maka Security** GitHub organization: reproducible benchmarks, documented failures, and a stdlib-only core suitable for any domain that needs **associative recall under forensic integrity**.

## What this engine is for

- **General:** episodic memory with `r = 0` as “now,” append-only hash chains, reinforcement, multi-hop links, and capped growth.
- **Domain-agnostic:** store any cue-addressed observations; benchmarks in this repo use a **synthetic security-flavored corpus** as one stress test, not as the product definition.

## What this branch is not

- Not a red-team or exploit framework.
- Not connected to Aconitum / `redworkflow` or customer systems.
- Not a claim that geometry alone replaces text or vector retrieval (see Finding 004 / Experiment 007).

## Publishing checklist

- [x] `LICENSE`, `NOTICE`, `SECURITY.md`, `docs/WHITEPAPER.md`, and this file on `public`.
- [ ] `FINDINGS.md` includes failures and regressions on each release.
- [ ] No secrets or private paths in git history (use a fresh mirror if unsure).
- [ ] MITRE ATT&CK® attributed in README where technique IDs appear.
- [ ] Remote `origin` → `https://github.com/Maka-Security/sphere-memory.git`.

## Relationship to `main`

Development may continue on feature branches; maintainers merge or cherry-pick release-ready commits onto `public`. Prefer small, reviewable diffs with measured outcomes under `docs/findings/`.