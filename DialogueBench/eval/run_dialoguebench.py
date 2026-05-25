"""Reference DialogueBench evaluation driver.

For each of the 152 gold dialogues:

  1. Extract the clinician turns as a fixed script.
  2. Ask the simulator under test to generate each parent turn given the
     dialogue so far.
  3. Score each generated parent turn on (grounding, topic_consistency)
     using the frozen judge prompt in `judge_prompt.py`, with 3-call
     median voting per dim.
  4. Aggregate: mean_grounding and mean_topic_consistency per dialogue,
     then macro-average across dialogues.

Usage:
    pip install anthropic
    export ANTHROPIC_API_KEY=sk-...

    python run_dialoguebench.py \
        --simulator my_sim_module:generate_parent_turn \
        --out dialoguebench_results.jsonl
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from judge_prompt import JUDGE_SYSTEM, build_user_prompt

EVAL_DIR = Path(__file__).resolve().parent
DATA_PATH = EVAL_DIR.parent / "gold" / "dialoguebench_gold_152.jsonl"

DEFAULT_JUDGE_MODEL = "claude-haiku-4-5-20251001"
DEFAULT_WORKERS = 8
JUDGE_CALLS_PER_TURN = 3   # 3-call median voting (v5 protocol)


def load_gold() -> list:
    return [json.loads(line) for line in open(DATA_PATH)]


def import_simulator(spec: str):
    mod_name, fn_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    return getattr(mod, fn_name)


def extract_json(s: str) -> dict | None:
    s = s.strip()
    if s.startswith("```"):
        s = s.strip("`")
        if s.startswith("json"):
            s = s[4:]
    try:
        return json.loads(s)
    except Exception:
        i = s.find("{")
        j = s.rfind("}")
        if i >= 0 and j > i:
            try:
                return json.loads(s[i:j + 1])
            except Exception:
                return None
    return None


def judge_one(client, model, clin_turn: str, parent_turn: str) -> dict | None:
    msg = client.messages.create(
        model=model,
        max_tokens=600,
        system=JUDGE_SYSTEM,
        messages=[{"role": "user", "content": build_user_prompt(clin_turn, parent_turn)}],
    )
    return extract_json(msg.content[0].text)


def median_judge(client, model, clin_turn, parent_turn, n_calls=JUDGE_CALLS_PER_TURN):
    gs, tcs = [], []
    for _ in range(n_calls):
        d = judge_one(client, model, clin_turn, parent_turn)
        if not d:
            continue
        if isinstance(d.get("grounding"), int):
            gs.append(d["grounding"])
        if isinstance(d.get("topic_consistency"), int):
            tcs.append(d["topic_consistency"])
    if not gs or not tcs:
        return None
    return {
        "grounding": statistics.median(gs),
        "topic_consistency": statistics.median(tcs),
        "n_valid_votes_g": len(gs),
        "n_valid_votes_tc": len(tcs),
    }


def score_dialogue(client, model, item, simulator):
    convs = item["conversations"]   # ShareGPT-style: {"from": "human"|"gpt", "value": str}
    clin_turns = [t["value"] for t in convs if t["from"] == "human"]

    history = []     # what the simulator sees, in dict form
    per_turn = []

    for ci, clin in enumerate(clin_turns):
        parent_resp = simulator(clin_turns, history, clin)
        scored = median_judge(client, model, clin, parent_resp)
        per_turn.append({
            "turn_idx": ci,
            "clinician": clin,
            "parent_response": parent_resp,
            "scores": scored,
        })
        history.append({"speaker": "clinician", "text": clin})
        history.append({"speaker": "parent", "text": parent_resp})

    gs = [t["scores"]["grounding"] for t in per_turn if t["scores"]]
    tcs = [t["scores"]["topic_consistency"] for t in per_turn if t["scores"]]
    return {
        "conv_idx": item["conv_idx"],
        "n_turns_scored": len(gs),
        "mean_grounding": statistics.mean(gs) if gs else None,
        "mean_topic_consistency": statistics.mean(tcs) if tcs else None,
        "per_turn": per_turn,
    }


def report(records, out_path: Path):
    means_g = [r["mean_grounding"] for r in records if r["mean_grounding"] is not None]
    means_tc = [r["mean_topic_consistency"] for r in records if r["mean_topic_consistency"] is not None]
    print(f"\nDialogueBench-Gold: scored {len(records)} dialogues")
    print(f"  macro-avg grounding         = {statistics.mean(means_g):.3f}")
    print(f"  macro-avg topic_consistency = {statistics.mean(means_tc):.3f}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {len(records)} dialogue records to {out_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulator", required=True,
                        help="module:callable, e.g. my_pkg.sim:generate_parent_turn")
    parser.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--out", default="dialoguebench_results.jsonl")
    args = parser.parse_args()

    try:
        from anthropic import Anthropic
    except ImportError:
        print("pip install anthropic", file=sys.stderr)
        sys.exit(2)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("set ANTHROPIC_API_KEY", file=sys.stderr)
        sys.exit(2)

    client = Anthropic()
    simulator = import_simulator(args.simulator)
    items = load_gold()
    if args.limit:
        items = items[:args.limit]

    print(f"Running DialogueBench-Gold on {len(items)} dialogues, "
          f"judge={args.judge_model}, workers={args.workers}, "
          f"{JUDGE_CALLS_PER_TURN}-call median voting")

    records = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(score_dialogue, client, args.judge_model, it, simulator) for it in items]
        for i, fut in enumerate(as_completed(futures), 1):
            records.append(fut.result())
            if i % 10 == 0:
                print(f"  {i}/{len(items)} dialogues done ({time.time()-t0:.0f}s)")

    report(records, Path(args.out))


if __name__ == "__main__":
    main()
