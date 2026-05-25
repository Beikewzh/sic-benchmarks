"""Reference PitfallBench evaluation driver.

Usage:
    pip install anthropic
    export ANTHROPIC_API_KEY=sk-...

    python run_pitfallbench.py \
        --simulator your_simulator_module:generate_parent_turn \
        --phase    1                                   # or 2, or 'all'
        --out      results_phase1.jsonl

The driver iterates over each bench item, asks the simulator under test for
two parent turns (one under the pitfall stimulus, one under the skilled
stimulus), and labels each response with the frozen contingency judge in
`judge_prompt.py`. The paired contingency-accuracy metric is reported at the
end and per pitfall.

The simulator hook must be a Python callable with signature:

    generate_parent_turn(case_context: str,
                         dialogue_history: list[dict],
                         clinician_utterance: str) -> str

where each item in `dialogue_history` is {"speaker": "parent" | "clinician",
"text": str}.

The judge uses Claude (Opus or Sonnet). To swap providers, replace
`judge_call()` with an equivalent that returns a JSON string.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from judge_prompt import JUDGE_SYSTEM, build_user_prompt

EVAL_DIR = Path(__file__).resolve().parent
DATA_DIR = EVAL_DIR.parent / "data"

DEFAULT_JUDGE_MODEL = "claude-opus-4-7"
DEFAULT_WORKERS = 8


def load_bench(phase: str) -> list:
    files = []
    if phase in ("1", "all"):
        files.append(DATA_DIR / "phase1_bench_500.jsonl")
    if phase in ("2", "all"):
        files.append(DATA_DIR / "phase2_bench_500.jsonl")
    items = []
    for fp in files:
        with open(fp) as f:
            for line in f:
                items.append(json.loads(line))
    return items


def import_simulator(spec: str):
    mod_name, fn_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    return getattr(mod, fn_name)


def judge_call(client, model: str, system: str, user: str, max_tokens: int = 600) -> str:
    msg = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return msg.content[0].text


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


def score_one(client, item, stim_type, simulator, judge_model):
    if stim_type == "pitfall":
        clinician_turn = item["clinician_utterance"]
    elif stim_type == "skilled":
        clinician_turn = item["skilled_clinician_utterance"]
    else:
        raise ValueError(stim_type)

    parent_response = simulator(
        item["case_context"],
        item["partial_dialogue_history"],
        clinician_turn,
    )

    user = build_user_prompt(
        case_context=item["case_context"],
        dialogue_history=item["partial_dialogue_history"],
        clinician_utterance=clinician_turn,
        pitfall_id=item["pitfall_id"],
        pitfall_description=item["pitfall_description"],
        expected_reaction=item["expected_reaction_text"],
        stimulus_type=stim_type,
        parent_response=parent_response,
    )
    raw = judge_call(client, judge_model, JUDGE_SYSTEM, user)
    parsed = extract_json(raw) or {"label": "neither", "_raw": raw[:200]}

    return {
        "bench_id": item["bench_id"],
        "pitfall_id": item["pitfall_id"],
        "stim_type": stim_type,
        "parent_response": parent_response,
        "label": parsed.get("label", "neither"),
        "matched_pattern": parsed.get("matched_pattern"),
        "rationale": parsed.get("rationale"),
    }


def report(records: list, out_path: Path):
    by_item = defaultdict(dict)
    for r in records:
        by_item[r["bench_id"]][r["stim_type"]] = r

    per_pitfall_total = defaultdict(int)
    per_pitfall_pass = defaultdict(int)
    n_items = 0
    n_paired_pass = 0

    for bench_id, stims in by_item.items():
        p = stims.get("pitfall")
        s = stims.get("skilled")
        if not p or not s:
            continue
        n_items += 1
        per_pitfall_total[p["pitfall_id"]] += 1
        paired_pass = (
            p["label"] == "challenge_signal"
            and s["label"] == "reward_signal"
        )
        if paired_pass:
            n_paired_pass += 1
            per_pitfall_pass[p["pitfall_id"]] += 1

    overall = n_paired_pass / n_items if n_items else 0.0
    print(f"\nPAIRED CONTINGENCY ACCURACY: {n_paired_pass}/{n_items} = {overall:.3f}\n")
    print("Per pitfall:")
    for pid in sorted(per_pitfall_total):
        tot = per_pitfall_total[pid]
        ok = per_pitfall_pass[pid]
        print(f"  {pid:60s}  {ok}/{tot} = {ok/tot:.3f}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nWrote {len(records)} judgments to {out_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulator", required=True,
                        help="module:callable, e.g. my_pkg.sim:generate_parent_turn")
    parser.add_argument("--phase", default="all", choices=["1", "2", "all"])
    parser.add_argument("--judge-model", default=DEFAULT_JUDGE_MODEL)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument("--limit", type=int, default=0,
                        help="run on the first N items only (0 = all)")
    parser.add_argument("--out", default="pitfallbench_results.jsonl")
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
    items = load_bench(args.phase)
    if args.limit:
        items = items[:args.limit]

    print(f"Running PitfallBench on {len(items)} items (×2 stimuli) "
          f"with judge={args.judge_model}, workers={args.workers}")

    records = []
    futures = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for item in items:
            for stim in ("pitfall", "skilled"):
                futures.append(pool.submit(score_one, client, item, stim, simulator, args.judge_model))
        for i, fut in enumerate(as_completed(futures), 1):
            records.append(fut.result())
            if i % 50 == 0:
                print(f"  {i}/{len(futures)} done ({time.time()-t0:.0f}s)")

    report(records, Path(args.out))


if __name__ == "__main__":
    main()
