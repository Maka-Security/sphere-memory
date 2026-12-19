# Security policy

## Scope

This repository is a **research sandbox** for geometric, hash-chained memory. It is not a production service and must not receive real customer, engagement, or classified data.

## Reporting vulnerabilities

Report issues in this codebase through [GitHub Security Advisories](https://github.com/Maka-Security/sphere-memory/security/advisories) for the **Maka-Security/sphere-memory** repository, or contact Maka Security through your usual channel if you do not have GitHub access.

## Contributor rules

1. **No customer or engagement data** in commits, logs, or experiments.
2. **No credentials** (API keys, tokens, hostnames tied to live assessments).
3. Experiments use **synthetic or public-domain** corpora only.
4. The live monitor binds **127.0.0.1** only by design.

Violations should be reverted before merge to the `public` branch.