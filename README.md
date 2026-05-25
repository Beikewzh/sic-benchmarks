# SIC Benchmarks — PitfallBench and DialogueBench

Two clinician-anchored benchmarks for evaluating parent-simulator agents in
**pediatric Serious Illness Communication (SIC)** training, accompanying the
paper *(anonymized for double-blind review)*.

| Benchmark | Items | Granularity | Measures |
|-----------|-------|-------------|----------|
| **PitfallBench**  | 1,000 turn-level items | Single trigger turn | Contingent adaptation to clinician skill vs. pitfall |
| **DialogueBench** | 152 gold dialogues    | Full multi-turn conversation | Grounding + topic consistency across an entire encounter |
| *SIC-SimCorpus*   | 8,391 silver dialogues | Full multi-turn (finetuning substrate) | Released alongside DialogueBench-Gold |

Both resources are anchored in the published Serious Illness Conversation Guide
for Pediatrics curriculum and constructed in close collaboration with
pediatric SIC clinicians. License: **CC BY-NC-SA 4.0** (see `LICENSE`).

---

## Repository layout

```
.
├── PitfallBench/
│   ├── data/
│   │   ├── phase1_bench_500.jsonl     # 500 items, 5 Phase-1 pitfalls
│   │   ├── phase2_bench_500.jsonl     # 500 items, 5 Phase-2 pitfalls
│   │   └── SHA256SUMS.txt
│   └── eval/
│       ├── run_pitfallbench.py        # End-to-end eval driver
│       ├── judge_prompt.py            # Frozen 3-way contingency-judge prompt
│       └── README.md
│
├── DialogueBench/
│   ├── gold/
│   │   ├── dialoguebench_gold_152.jsonl   # 152 expert-reviewed dialogues
│   │   └── SHA256SUMS.txt
│   ├── silver/
│   │   ├── sic_simcorpus_silver_8391.jsonl.gz   # 8,391 silver dialogues
│   │   └── SHA256SUMS.txt
│   └── eval/
│       ├── run_dialoguebench.py       # End-to-end eval driver
│       ├── judge_prompt.py            # Frozen 2-axis turn-scoring prompt (v4)
│       └── README.md
│
├── DATASHEET.md                       # Datasheet-for-Datasets card
├── LICENSE                            # CC BY-NC-SA 4.0
└── README.md                          # this file
```

---

## PitfallBench (turn-level, 1,000 items)

### What it measures

Each item pairs a clinician *pitfall* move with its curriculum-defined *skilled*
alternative under the **same** dialogue context. The parent simulator under
test is asked to generate the next parent utterance given (case context +
dialogue history + one clinician move). A judge LLM then classifies the
generated response as **`challenge_signal`**, **`reward_signal`**, or
**`neither`** relative to the documented expected reaction.

Successful simulators must **discriminate contingently**: produce a challenge
signal under the pitfall stimulus AND a reward signal under the skilled
stimulus. Models that default to constant escalation (or constant cooperation)
fail one half of the pair.

### Item schema (truncated)

```json
{
  "bench_id": "BENCH_PHASE1_001",
  "phase": "phase_1",
  "case_id": "CASE_LILY_CHEN",
  "case_dimensions": {"setting": "Neuro", "child_age": "school-age", ...},
  "case_context": "Pediatric Neurology. 7-year-old ...",
  "pitfall_id": "P1_misses_emotion_cue_or_permission",
  "pitfall_description": "Misses early emotion cue, forgets to ask permission",
  "core_skill": "Asking permission to proceed; Responding to emotion",

  "partial_dialogue_history": [
    {"speaker": "parent", "text": "..."},
    ...
  ],

  "clinician_utterance":         "<pitfall move>",
  "stimulus_rationale":          "<why this commits the pitfall>",
  "skilled_clinician_utterance": "<skilled alternative>",
  "skilled_rationale":           "<why this avoids the pitfall>",

  "expected_reaction_text":      "<documented parent reaction under pitfall>",
  "skilled_expected_reaction":   "<documented parent reaction under skilled move>",

  "_opus_qa": { "overall_pass": true, "rationale": "..." }
}
```

### Phase coverage

| File | Phase | Pitfalls covered |
|------|-------|------------------|
| `phase1_bench_500.jsonl` | Phase 1 (early conversation) | P1–P5 |
| `phase2_bench_500.jsonl` | Phase 2 (mid/late conversation) | P6–P10 |

100 underlying pediatric cases × 10 pitfalls × 2 stimuli (pitfall / skilled) ≈
1,000 items, stratified across 12 pediatric care settings, child ages 0–18,
multiple disease categories, and diverse family configurations.

### Loading

```python
import json
items = [json.loads(line) for line in open("PitfallBench/data/phase1_bench_500.jsonl")]
assert len(items) == 500
print(items[0]["pitfall_id"], items[0]["clinician_utterance"])
```

### Evaluating a parent simulator

See `PitfallBench/eval/README.md` for the full driver. Pseudocode:

```python
for item in items:
    for stim_type, clin_turn in [("pitfall",  item["clinician_utterance"]),
                                  ("skilled", item["skilled_clinician_utterance"])]:
        parent_resp = my_simulator(item["case_context"],
                                   item["partial_dialogue_history"],
                                   clin_turn)
        label = judge(item, stim_type, parent_resp)   # challenge / reward / neither
        record(item["bench_id"], stim_type, label)

# Headline metric: paired contingency accuracy =
#   fraction of items where stim=pitfall gets challenge_signal
#   AND stim=skilled gets reward_signal.
```

---

## DialogueBench (full-dialogue, 152 gold + 8,391 silver)

### What it measures

Each gold item is a multi-turn parent–clinician dialogue scored on a
**two-axis rubric** (1–3 per parent turn):

- **Grounding** — does each parent turn answer what the clinician's
  immediately-preceding turn said or asked?
- **Topic consistency** — does the parent stay coherent without drift,
  contradiction, or invented facts?

At evaluation time, the clinician turns from a benchmark dialogue are held
fixed as a script. The simulator under test generates parent responses in
place of the original turns, and the generated responses are scored using the
two-axis rubric by independent LLM raters (3-call median voting per dim).

### Item schema

```json
{
  "conv_idx": 6722,
  "n_parent_turns": 7,
  "n_scored_turns": 7,
  "n_valid_votes": 3,
  "per_turn": [
    {"parent_turn_idx": 1, "grounding": 3, "topic_consistency": 3},
    ...
  ],
  "mean_grounding": 2.86, "mean_topic_consistency": 3.0,
  "min_grounding":  2,    "min_topic_consistency":  3,
  "is_gold": true,
  "rationale": "<reviewer-style notes>",
  "system":   "<simulator-side system prompt used to record the dialogue>",
  "conversations": [
    {"from": "human", "value": "..."},   // clinician
    {"from": "gpt",   "value": "..."},   // parent
    ...
  ]
}
```

All 152 records have `is_gold: true`.

### Silver corpus

`silver/sic_simcorpus_silver_8391.jsonl.gz` contains the full 8,391-dialogue
synthetic corpus from which the gold tier was distilled. Each record has
richer fields (`persona`, `case`, `turns`, `dialogue_provider`, ...) — see
`DialogueBench/eval/README.md` for the silver schema. The silver tier is
released as a **finetuning substrate** under the same license; it has *not*
been individually reviewed by clinicians.

```bash
gunzip -k DialogueBench/silver/sic_simcorpus_silver_8391.jsonl.gz
# -> sic_simcorpus_silver_8391.jsonl  (≈ 108 MiB, 8,391 lines)
```

### Loading and evaluating

```python
import json
gold = [json.loads(line) for line in open("DialogueBench/gold/dialoguebench_gold_152.jsonl")]

for item in gold:
    clinician_script = [t["value"] for t in item["conversations"] if t["from"] == "human"]
    gen_parent_turns = simulate_with_my_model(clinician_script)
    scores = judge_each_turn(clinician_script, gen_parent_turns)
    record(item["conv_idx"], scores)
```

See `DialogueBench/eval/README.md` for the full driver.

---

## Reproducing paper numbers

The repo contains the frozen judge prompts and minimal eval drivers used in
the paper. Headline metrics:

- **PitfallBench**: paired contingency accuracy (challenge under pitfall AND
  reward under skilled), reported per pitfall and overall.
- **DialogueBench**: mean grounding and mean topic_consistency, macro-averaged
  per parent turn then averaged across the 152 gold dialogues.

Reproducing the numbers requires an LLM API key (Anthropic, OpenAI, or
Google) — set in `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GOOGLE_API_KEY`.
Total judge calls: ≈ 2,000 for PitfallBench (1,000 items × 2 stimuli) and
≈ 1,000 turns × 3 calls ≈ 3,000 for DialogueBench.

---

## Versioning and integrity

Every JSONL ships with a SHA-256 sidecar. The canonical hashes are:

```
phase1_bench_500.jsonl              796e761053ca8dff6245786be5182a2fd34cc70c3c50d20b055c9db9a4b357b3
phase2_bench_500.jsonl              097f17e434fd43f10bb1644947157cb4f5f8fd73dafdb35a3517231bb21375a1
dialoguebench_gold_152.jsonl        b47f8a1b3d6c94056b1dfbb846f366f5bf044a241f87bb2d3782fb6b480f43c7
sic_simcorpus_silver_8391.jsonl.gz  67ff124e82701d4bca3173dcb4aa21ccd1b27648e2e5aa70e5faab07589ef9b0
```

Run `shasum -a 256 -c PitfallBench/data/SHA256SUMS.txt` (and the analogous
commands under `DialogueBench/{gold,silver}/`) to verify integrity.

---

## Citation

Citation is withheld for double-blind review. After acceptance, this section
will be updated with a BibTeX entry.

## License

Released under [**CC BY-NC-SA 4.0**](https://creativecommons.org/licenses/by-nc-sa/4.0/).
Commercial use is **not** permitted. See `LICENSE` for the full text and
`DATASHEET.md` for intended-use, limitations, and ethical considerations.
