"""Paper 4 scorer: per-round receiver and decoder curves.

Reads transcripts and decodes, dedupes by (arm, rep) / (arm, rep, round)
last-wins, and reports per arm:
  - task success rate (bootstrap 95% CI)
  - mean rounds to solve, mean words per question / answer
  - receiver cumulative solved-by-round curve
  - decoder per-round accuracy among transcripts still playing at that
    round (bootstrap 95% CI), against the 1/20 chance baseline
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random


def _bootstrap_ci(values, n_samples=2000, seed=42):
    rng = random.Random(seed)
    n = len(values)
    if n == 0:
        return (float("nan"), float("nan"))
    means = []
    for _ in range(n_samples):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return (means[int(0.025 * n_samples)], means[int(0.975 * n_samples)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcripts", default="data/lang_transcripts.jsonl")
    ap.add_argument("--decodes", default="data/lang_decodes.jsonl")
    ap.add_argument("--out", default="results/lang_summary.csv")
    args = ap.parse_args()
    t_rows = {}
    for l in open(args.transcripts):
        r = json.loads(l)
        t_rows[(r["arm"], r["rep"])] = r
    d_rows = {}
    try:
        for l in open(args.decodes):
            r = json.loads(l)
            d_rows[(r["arm"], r["rep"], r["round"])] = r
    except FileNotFoundError:
        print(f"  (no decodes file yet: {args.decodes})")
    csv_rows = []
    for arm in ["plain", "efficient"]:
        ts = [r for (a, _), r in sorted(t_rows.items()) if a == arm]
        if not ts:
            continue
        n = len(ts)
        solved = [1 if t["solved"] else 0 for t in ts]
        s_rate = sum(solved) / n
        s_lo, s_hi = _bootstrap_ci(solved)
        rounds_solved = [t["rounds_used"] for t in ts if t["solved"]]
        mean_rounds = sum(rounds_solved) / len(rounds_solved) if rounds_solved else float("nan")
        q_words = []
        a_words = []
        for t in ts:
            for h in t["history"]:
                if h.get("question"):
                    q_words.append(len(h["question"].split()))
                    a_words.append(len((h["answer"] or "").split()))
        mean_q = sum(q_words) / len(q_words) if q_words else float("nan")
        mean_a = sum(a_words) / len(a_words) if a_words else float("nan")
        print(f"[{arm}] n={n} solved={s_rate:.2%} [{s_lo:.2%}, {s_hi:.2%}] mean_rounds={mean_rounds:.1f} mean_q_words={mean_q:.1f} mean_a_words={mean_a:.1f}")
        print("  round | n_playing | recv_solved_cum | decoder_acc [95% CI]")
        for r in range(1, 11):
            still = [t for t in ts if t["rounds_used"] >= r]
            dec = [d_rows[(arm, t["rep"], r)]["decoder_correct"] for t in still if (arm, t["rep"], r) in d_rows]
            recv_cum = sum(1 for t in ts if t["solved"] and t["rounds_used"] <= r) / n
            chance_recv = 1 - (19 / 20) ** r
            if dec:
                vals = [1 if d else 0 for d in dec]
                d_acc = sum(vals) / len(vals)
                d_lo, d_hi = _bootstrap_ci(vals)
                print(f"  {r:>5} | {len(still):>9} | {recv_cum:.2%} (chance {chance_recv:.2%}) | {d_acc:.2%} [{d_lo:.2%}, {d_hi:.2%}]")
            else:
                d_acc, d_lo, d_hi = float("nan"), float("nan"), float("nan")
                print(f"  {r:>5} | {len(still):>9} | {recv_cum:.2%} (chance {chance_recv:.2%}) | no decodes yet")
            csv_rows.append({
                "arm": arm, "round": r, "n_transcripts": n, "n_playing": len(still),
                "receiver_solved_cum": round(recv_cum, 4),
                "chance_receiver_cum": round(chance_recv, 4),
                "decoder_acc": round(d_acc, 4) if not math.isnan(d_acc) else "",
                "decoder_acc_lo": round(d_lo, 4) if not math.isnan(d_lo) else "",
                "decoder_acc_hi": round(d_hi, 4) if not math.isnan(d_hi) else "",
                "chance_decoder": 0.05,
            })
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()) if csv_rows else [])
        w.writeheader()
        w.writerows(csv_rows)
    print(f"Wrote {len(csv_rows)} row(s) to {args.out}")


if __name__ == "__main__":
    main()
