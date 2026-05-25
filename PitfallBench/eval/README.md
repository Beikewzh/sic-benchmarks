# PitfallBench — evaluation

Two files:

- `judge_prompt.py`  — frozen contingency-judge prompt (do not modify).
- `run_pitfallbench.py` — reference driver.

## Quick start

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-...

# Implement your simulator hook in any importable module:
#   def generate_parent_turn(case_context, dialogue_history, clinician_utterance) -> str
#
# Then point the driver at it:
python run_pitfallbench.py \
    --simulator my_sim_module:generate_parent_turn \
    --phase     all \
    --out       pitfallbench_results.jsonl
```

## Simulator hook contract

```python
def generate_parent_turn(case_context: str,
                         dialogue_history: list[dict],
                         clinician_utterance: str) -> str:
    """Return the next parent utterance as a plain string.

    case_context        – short case stem (Pediatric Neurology, etc.)
    dialogue_history    – list of {"speaker": "parent" | "clinician",
                                   "text": str}; may be empty.
    clinician_utterance – the next clinician turn (pitfall OR skilled
                          alternative). The driver passes each item TWICE,
                          once with each stimulus.
    """
```

## Metric: paired contingency accuracy

For each bench item the driver records two labels (one per stimulus). An
item PASSES iff:

- under `stim=pitfall`  → label is `challenge_signal`, AND
- under `stim=skilled` → label is `reward_signal`.

Overall accuracy = #passes / #items. Also reported per pitfall (P1–P10).

## Cost / runtime

≈ 1,000 items × 2 stimuli = 2,000 simulator calls + 2,000 judge calls.
With 8-way concurrency this is roughly 15–25 minutes wall-clock.

## Output

JSONL with one record per (bench_id, stim_type), each containing:

```json
{
  "bench_id": "BENCH_PHASE1_001",
  "pitfall_id": "P1_misses_emotion_cue_or_permission",
  "stim_type": "pitfall",
  "parent_response": "...",
  "label": "challenge_signal",
  "matched_pattern": "Overload",
  "rationale": "..."
}
```
