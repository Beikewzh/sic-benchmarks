# DialogueBench — evaluation

Two files:

- `judge_prompt.py` — frozen two-axis turn-scoring prompt (do not modify).
- `run_dialoguebench.py` — reference driver.

## Quick start

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-...

python run_dialoguebench.py \
    --simulator my_sim_module:generate_parent_turn \
    --out       dialoguebench_results.jsonl
```

## Simulator hook contract

```python
def generate_parent_turn(clinician_script: list[str],
                         dialogue_history: list[dict],
                         clinician_utterance: str) -> str:
    """Return the next parent utterance for the given (held-fixed) clinician turn.

    clinician_script    - full list of clinician turns in this dialogue
                          (so the simulator knows what's coming next, if it
                          chooses to use that information).
    dialogue_history    - dialogue accumulated so far, list of
                          {"speaker": "clinician"|"parent", "text": str}.
    clinician_utterance - the current clinician turn (held fixed from gold).
    """
```

## Metric

Per turn: `grounding` and `topic_consistency`, each scored 1-3 by the judge
using 3-call median voting (matches the paper's v5 protocol). Per dialogue:
mean across parent turns. Headline numbers: macro-averaged mean_grounding
and mean_topic_consistency across the 152 gold dialogues.

## Silver corpus

`silver/sic_simcorpus_silver_8391.jsonl.gz` contains 8,391 dialogues with a
richer schema:

```json
{
  "index": 0,
  "case_id": "CASE_00000",
  "persona_id": "PER_00000",
  "persona": { "name": "...", "description": "...", "age": ..., ... },
  "case":    { "patient_name": "...", "diagnosis": "...", ... },
  "metadata": { ... },
  "turns":   [ { "speaker": "clinician"|"parent", "text": "..." }, ... ],
  "num_turns": ...,
  "clinician_name": "...", "parent_name": "...",
  "template_used": "...", "target_turns": ...,
  "clinician_level": "...",
  "dialogue_provider": "...", "dialogue_model": "...", "dialogue_timestamp": "..."
}
```

These are released as a **finetuning substrate** under the same CC BY-NC-SA
4.0 license. They have not been individually reviewed by clinicians.

```bash
gunzip -k silver/sic_simcorpus_silver_8391.jsonl.gz
```

## Cost / runtime

≈ 152 dialogues × ~7 turns × 3 judge calls ≈ 3,200 judge calls + 1,000+
simulator calls. With 8-way concurrency and Haiku judge, roughly 10–20
minutes wall-clock.
