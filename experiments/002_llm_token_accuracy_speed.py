"""Experiment 002 — Live LLM Token Consumption, Accuracy, and Speed.

Runs 4 memory conditions x 40 synthetic questions = 160 calls against
Hermes 3 8B on http://127.0.0.1:8093/v1/chat/completions (temperature=0.0,
strict JSON schema). Fail-fast on HTTP or JSON errors.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _synthetic import ANSWER_ENUM, Question, Record, _tok, build_benchmark_dataset, encode_cue

URL = "http://127.0.0.1:8093/v1/chat/completions"
SYSTEM = (
    "You select the single winning tool from the provided memory lines. "
    "Use ONLY the provided memory lines. If the exact cue has no recorded "
    "SUCCESS tool, reply with \"unknown\". Reply with JSON only."
)
SCHEMA: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "tool_answer",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"answer": {"type": "string", "enum": ANSWER_ENUM}},
            "required": ["answer"],
            "additionalProperties": False,
        },
    },
}


def chat(user_msg: str) -> tuple[str, int, int, float]:
    body = json.dumps({
        "model": "local-llm",
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.0,
        "max_tokens": 32,
        "stream": False,
        "cache_prompt": False,
        "response_format": SCHEMA,
    }).encode("utf-8")
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}")
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM endpoint unreachable at {URL}: {exc}") from exc
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    content = raw["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    usage = raw.get("usage") or {}
    return str(parsed["answer"]), int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)), elapsed_ms


def retrieve_raw_recency(records: list[Record], max_chars: int = 2800) -> list[str]:
    out: list[str] = []
    used = 0
    for rec in reversed(records):
        if used + len(rec.text) + 1 > max_chars:
            break
        out.append(rec.text)
        used += len(rec.text) + 1
    return out


def retrieve_keyword_recency(records: list[Record], q: Question, top_k: int = 5) -> list[str]:
    qtoks = _tok(f"{q.sector} {q.cue_key}")
    scored = []
    for rec in records:
        overlap = len(qtoks & rec.tokens)
        if overlap > 0:
            scored.append((overlap, rec.seq, rec.text))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    return [t for _, _, t in scored[:top_k]]


def main() -> None:
    mem, records, texts, questions = build_benchmark_dataset(seed=42)
    ok_start, msg_start = mem.verify_chain()
    assert ok_start, f"chain invalid at start: {msg_start}"

    # 1 warm-up call
    chat("Memory:\n(none)\n\nQuestion: sector=recon cue=warmup. Return unknown.")

    conditions = ["A_no_memory", "B_raw_recency", "C_keyword_recency", "D_sphere_memory"]
    raw_dump = retrieve_raw_recency(records, max_chars=2800)

    print(
        f"{'condition':18s} | {'acc%':>5s} | {'dir':>4s} | {'rw':>4s} | {'mh':>4s} | {'abs':>4s} | "
        f"{'fp%':>5s} | {'p_tok':>6s} | {'c_tok':>5s} | {'tok/ok':>7s} | {'ret_ms':>6s} | {'llm_ms':>6s}"
    )
    print("-" * 112)

    for cond in conditions:
        cat_ok = {"direct": 0, "reinforced": 0, "multihop": 0, "abstention": 0}
        cat_tot = {"direct": 0, "reinforced": 0, "multihop": 0, "abstention": 0}
        tot_p = 0
        tot_c = 0
        tot_ret = 0.0
        tot_llm = 0.0
        fp = 0

        for q in questions:
            tr0 = time.perf_counter()
            if cond == "A_no_memory":
                ctx_lines: list[str] = []
            elif cond == "B_raw_recency":
                ctx_lines = raw_dump
            elif cond == "C_keyword_recency":
                ctx_lines = retrieve_keyword_recency(records, q, top_k=5)
            else:
                ct, cp = encode_cue(q.sector, q.cue_key)
                hits = mem.recall(ct, cp, top_k=5, metric="angular")
                ctx_lines = [texts[nid] for nid, _score in hits if nid in texts]
            tot_ret += (time.perf_counter() - tr0) * 1000.0

            ctx_block = "\n".join(f"- {line}" for line in ctx_lines) if ctx_lines else "(none)"
            user_msg = f"Memory:\n{ctx_block}\n\nQuestion: {q.prompt}"
            ans, pt, ct_tok, lms = chat(user_msg)
            tot_p += pt
            tot_c += ct_tok
            tot_llm += lms

            cat_tot[q.category] += 1
            if ans == q.expected:
                cat_ok[q.category] += 1
            elif q.category == "abstention" and ans != "unknown":
                fp += 1

        correct = sum(cat_ok.values())
        n = len(questions)
        tok_per_ok = (tot_p / correct) if correct else float("inf")
        print(
            f"{cond:18s} | {correct / n * 100:5.1f} | "
            f"{cat_ok['direct']:2d}/{cat_tot['direct']:<1d} | "
            f"{cat_ok['reinforced']:2d}/{cat_tot['reinforced']:<1d} | "
            f"{cat_ok['multihop']:2d}/{cat_tot['multihop']:<1d} | "
            f"{cat_ok['abstention']:2d}/{cat_tot['abstention']:<1d} | "
            f"{fp / cat_tot['abstention'] * 100:5.1f} | "
            f"{tot_p / n:6.1f} | {tot_c / n:5.1f} | {tok_per_ok:7.1f} | "
            f"{tot_ret / n:6.2f} | {tot_llm / n:6.1f}"
        )

    ok_end, msg_end = mem.verify_chain()
    print(f"chain_verify_end={ok_end} ({msg_end})")


if __name__ == "__main__":
    main()
