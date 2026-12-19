# Literature Review

Verified foundational papers and recent agent-memory research underlying `sphere-memory`.

## 1. Expanding hyperbolic networks (radius = time)

- **Papadopoulos, Kitsak, Serrano, Boguñá & Krioukov (2012)** — *Popularity versus similarity in growing networks*, *Nature* 489, 537–540.  
  [nature.com/articles/nature11459](https://www.nature.com/articles/nature11459) (arXiv:1106.0286)  
  - **Key idea:** nodes arrive at birth time `t` with radial coordinate `r ~ ln(t)` (prominence/time) and angular coordinate `theta` (similarity). New links optimize the product of popularity and similarity (hyperbolic distance).
  - **Outcome:** accurately predicted link formation in the Internet topology, PGP web of trust, and *E. coli* metabolic networks.
  - **Our twist:** Papadopoulos puts the *oldest* node at `r = 0`; `sphere-memory` anchors `r = 0` to **now** and pushes older nodes outward while letting reinforcement pull useful nodes back inward.

- **Krioukov, Kitsak, Sinkovits, Rideout, Meyer & Boguñá (2012)** — *Network Cosmology*, *Nature Scientific Reports* 2, 793.  
  [arxiv.org/abs/1203.2109](https://arxiv.org/abs/1203.2109)  
  - **Key idea:** proves the large-scale growth dynamics of complex networks are asymptotically equivalent to causal sets in expanding de Sitter spacetime.

## 2. Coordinate-only routing and hierarchical balls

- **Krioukov, Papadopoulos, Kitsak, Vahdat & Boguñá (2010)** — *Hyperbolic geometry of complex networks*, *Phys. Rev. E* 82, 036106.  
  [arxiv.org/abs/1006.5169](https://arxiv.org/abs/1006.5169)  
  - **Key idea:** greedy geometric routing (forwarding to whichever neighbor is closest to the target coordinate, with no global table) achieves near-100% delivery and high resilience to node removal.

- **Nickel & Kiela (2017)** — *Poincaré Embeddings for Learning Hierarchical Representations*, *NeurIPS 2017*.  
  [arxiv.org/abs/1705.08039](https://arxiv.org/abs/1705.08039)  
  - **Key idea:** embeds hierarchical trees into a Poincaré ball where volume grows exponentially near the boundary `||x|| -> 1`, outperforming Euclidean embeddings in far fewer dimensions.
  - **Production outcome:** iHeartRadio paired empirical Bayes with hierarchical Poincaré embeddings ([arXiv:1907.12378](https://arxiv.org/html/1907.12378)) and achieved **+17.4% average listening time** (+9.72 min/user, `p < 0.0001`) over Collective Matrix Factorization.
  - **Known limitation:** under IEEE 754 `float64`, the Poincaré ball hits a numerical precision cliff near `||x|| -> 1` (effective stable radius ~38; see [Hyperbolic Large Language Models, arXiv:2509.05757](https://arxiv.org/abs/2509.05757) and [Multi-Component Floats, NeurIPS 2021](https://proceedings.neurips.cc/paper_files/paper/2021/hash/832353270aacb6e3322f493a66aaf5b9-Abstract.html)). `sphere-memory` avoids dividing by `1 - r^2` by storing native `t0` + `pull` and fixed-point micro-radian angles.

## 3. Incremental growth, splitting, and linking

- **Fritzke (1995)** — *A Growing Neural Gas Network Learns Topologies*, *NeurIPS 7*, 625–632.  
  [proceedings.neurips.cc/paper_files/paper/1994/file/d56b9fc4b0f1be8871f5e1c40c0067e7-Paper.pdf](https://proceedings.neurips.cc/paper_files/paper/1994/file/d56b9fc4b0f1be8871f5e1c40c0067e7-Paper.pdf)  
  - **Key idea:** starts with 2 nodes, moves nearest units toward inputs (Hebbian drift), links co-active units, splits/inserts units where local error accumulates, and ages out stale edges.

## 4. Episodic-semantic agent memory (2024–2026)

- **AriGraph (2024)** — *Learning Knowledge Graph World Models with Episodic Memory for LLM Agents*.  
  [arxiv.org/abs/2407.04363](https://arxiv.org/abs/2407.04363)
- **SYNAPSE (Jan 2026)** — *Empowering LLM Agents with Episodic-Semantic Memory via Spreading Activation*.  
  [arxiv.org/abs/2601.02744](https://arxiv.org/abs/2601.02744)
- **HyperMem (2026)** — *Hypergraph Memory for Long-Term Conversations* (92.73% on LoCoMo via topic/episode/fact hierarchy and coarse-to-fine retrieval).  
  [arxiv.org/html/2604.08256v2](https://arxiv.org/html/2604.08256v2)
