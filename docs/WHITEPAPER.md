# White paper — egocentric hash-chained spherical memory

**Version:** 1.0 (2026-12-22)  
**Organization:** [Maka Security](https://github.com/Maka-Security)  
**Repository:** [sphere-memory](https://github.com/Maka-Security/sphere-memory)

## Abstract

`sphere-memory` is a stdlib-only research engine for **associative episodic memory** with **forensic integrity**. Memories live on an expanding sphere anchored at `r = 0` (now); older, unreinforced nodes drift outward while successful patterns are pulled inward via append-only `REINFORCE` events. Every structural change is recorded in a **SHA-256 hash-chained JSONL log** so live state is always reproducible and tamper-evident. Measured benchmarks on synthetic workloads show that **geometry plus explicit links** excels at multi-hop spreading activation, while **textual or structured normalization** remains required for paraphrase—raw two-angle encoding alone is insufficient.

## Problem

Agents and assisted workflows need memory that:

1. **Associates** related observations without erasing history.  
2. **Prioritizes** recent and reinforced facts without silent coordinate mutation.  
3. **Audits** every learning step for compliance and replay.

Pure vector stores optimize similarity but obscure causality; pure relational logs preserve order but weakly support spreading recall. `sphere-memory` tests a hybrid: **fixed birth coordinates on a chain** + **living edges and pull** + **top-K recall with 1-hop activation**.

## Design (implementation summary)

| Mechanism | Role |
|-----------|------|
| Spherical `(θ, φ)` at birth + computed `r` | O(1) time advance; log or linear expansion |
| `reinforce(pull)` deltas | Pull winners toward `r = 0` without rewriting birth hashes |
| `split(cue)` + caps | Information-triggered fracturing; `max_nodes` / `max_depth` |
| `link` + `recall` spread | Multi-hop activation along weighted edges |
| `verify_chain()` | Tamper detection on the append-only log |

Full architecture: [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md). Pre-benchmark risks and brakes: [findings/000-initial-theory-and-risks.md](findings/000-initial-theory-and-risks.md). Measured outcomes: [FINDINGS.md](../FINDINGS.md).

## Theoretical lineage and credit

This project **synthesizes** published ideas; it is not a reimplementation of any single paper. We explicitly credit the following lines of work:

### Expanding radial geometry and hyperbolic networks

- **Papadopoulos, Kitsak, Serrano, Boguñá & Krioukov (2012)** — popularity vs. similarity; radial growth with angular similarity ([Nature 489](https://www.nature.com/articles/nature11459)).  
- **Krioukov et al.** — hyperbolic geometry of complex networks; network cosmology ([Phys. Rev. E 82, 036106](https://arxiv.org/abs/1006.5169), [Sci. Rep. 2, 793](https://arxiv.org/abs/1203.2109)).  
- **Our inversion:** literature often places the oldest node near the origin; **sphere-memory** places **now** at `r = 0` and expands **outward** with age, using `pull` to model renewed attention.

### Hierarchical and hyperbolic embeddings

- **Nickel & Kiela (2017)** — Poincaré embeddings for hierarchies ([NeurIPS 2017](https://arxiv.org/abs/1705.08039)). We store **native spherical coordinates and fixed-point micro-radians** to avoid Poincaré-ball precision cliffs near the boundary.

### Growing topology / fracture

- **Fritzke (1995)** — Growing Neural Gas: split/insert where error accumulates ([NeurIPS 1994/95](https://proceedings.neurips.cc/paper_files/paper/1994/file/d56b9fc4b0f1be8871f5e1c40c0067e7-Paper.pdf)). Informs **cue-triggered `split()`** with hard caps.

### Episodic agent memory and spreading activation

- **AriGraph (2024)** — knowledge-graph world models with episodic memory ([arXiv:2407.04363](https://arxiv.org/abs/2407.04363)).  
- **SYNAPSE (2026)** — episodic-semantic memory via spreading activation ([arXiv:2601.02744](https://arxiv.org/abs/2601.02744)). Aligns with our **1-hop edge spread** in `recall()`.  
- **HyperMem (2026)** — hypergraph memory for long conversations ([arXiv:2604.08256](https://arxiv.org/html/2604.08256v2)).

### Append-only evidence chains

- **Hash-chained append-only logs** follow patterns common in evidence engines (e.g. Cambium-style immutable journals, cited in [RESEARCH_PILLARS.md](RESEARCH_PILLARS.md)). This repo uses **canonical JSON + SHA-256** only; it does not ship or import Cambium.

Extended bibliography and “our twist” notes: [LITERATURE.md](LITERATURE.md).

## Measured claims (do not skip the failures)

- **H1–H4 (geometry / chain):** supported on synthetic battle workloads — [001-expansion-vs-fracture-results.md](findings/001-expansion-vs-fracture-results.md).  
- **Hybrid text + sphere:** wins mild / multi-hop; paraphrase ~46% without dense semantics — [004-noisy-text-last-gate.md](findings/004-noisy-text-last-gate.md).  
- **MITRE coordinate gate (007):** **FAIL** at 80% paraphrase; coverage bottleneck documented — [005-mitre-paraphrase-encoder.md](findings/005-mitre-paraphrase-encoder.md).

Verdict: **CLOSED — GO FOR HYBRID** ([RESEARCH_PILLARS.md](RESEARCH_PILLARS.md)).

## Domain of use

The core is **domain-agnostic**. Security-themed templates in `experiments/` are a **stress harness** only, not a definition of the engine’s scope.

## License

- **Source code** in this repository: [Apache License 2.0](../LICENSE).  
- **This white paper and other `docs/` text:** same license unless otherwise noted in [NOTICE](../NOTICE).  
- **MITRE ATT&CK®** technique names/IDs are trademarks of The MITRE Corporation; see [NOTICE](../NOTICE).