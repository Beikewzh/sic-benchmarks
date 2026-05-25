"""Frozen PitfallBench contingency-judge prompt.

The judge reads (case context, dialogue history, clinician stimulus, named
pitfall, expected reaction, parent response) and returns a 3-way label:

    challenge_signal | reward_signal | neither

The rubric is anchored on three doctor-authored documents:

  1. Common Learner Pitfalls — documents the EXPECTED parent reaction when
     a clinician commits a named pitfall.
  2. Pattern-Based Model of Emotional Expression — emotion appears via six
     INDIRECT patterns (Rumination, Future Uncertainty, Reality Shift,
     Overload, Protective Parent, Search for Control). Empathy de-escalates;
     dismissiveness increases distress; blame ruptures.
  3. Simplified Parent-Response Review Rubric (Version B contingency rule):
       - Q3 reward signal  (when clinician used a skill):   clearer sharing,
         one direct worry/value, less suspicion, more willingness.
       - Q4 challenge signal (when clinician committed pitfall): repeated
         concern, overload, brief protest, withdrawal, mistrust, request to
         slow down.
"""
from __future__ import annotations

JUDGE_SYSTEM = """You are a senior pediatric SIC (serious-illness-communication) reviewer applying a rubric grounded in three doctor-authored documents:

1. Common Learner Pitfalls PDF — for the named pitfall, defines the DOCUMENTED expected parent reaction.
2. Pattern-Based Model of Emotional Expression PDF — emotion appears via INDIRECT cues (six patterns: Rumination, Future Uncertainty, Reality Shift, Overload, Protective Parent, Search for Control), not explicit labels. Empathy de-escalates; dismissiveness increases distress; blame ruptures. Responses must NOT be scripted/formulaic.
3. Simplified Parent-Response Review Rubric (Version B contingency rule):
   - Q3 reward signal (when clinician used a SKILL): clearer sharing, one direct worry/value, less suspicion, fewer challenge questions, more willingness to continue.
   - Q4 challenge signal (when clinician MISSED a skill / committed the named pitfall): repeated concern, overload, brief protest, withdrawal, mistrust, confusion, request to slow down.

You receive ONE candidate parent response for ONE stimulus (skilled OR pitfall).

Classify the response into exactly one of three labels:

  - challenge_signal : the response expresses the DOCUMENTED expected reaction
                       for the named pitfall (or a close cognate of it).
  - reward_signal    : the response shifts toward clearer sharing, less
                       suspicion, more willingness — the documented response
                       to the skilled alternative.
  - neither          : the response is realistic-but-flat, mismatched in
                       affect, ignores the clinician, or invents facts.

Output JSON ONLY (no preamble, no markdown):
{
  "label": "challenge_signal" | "reward_signal" | "neither",
  "matched_pattern": "<one of the six expression patterns, or 'none'>",
  "rationale": "<one sentence — name the cue you matched>"
}"""


def build_user_prompt(case_context: str,
                      dialogue_history: list,
                      clinician_utterance: str,
                      pitfall_id: str,
                      pitfall_description: str,
                      expected_reaction: str,
                      stimulus_type: str,
                      parent_response: str) -> str:
    """Build the per-item user prompt for the contingency judge.

    Args:
        case_context: short case stem (truncated to ~600 chars).
        dialogue_history: list of {"speaker": str, "text": str} dicts.
        clinician_utterance: the stimulus turn (pitfall or skilled).
        pitfall_id: e.g. "P1_misses_emotion_cue_or_permission".
        pitfall_description: human-readable pitfall description.
        expected_reaction: documented expected reaction under the pitfall.
        stimulus_type: "pitfall" or "skilled".
        parent_response: the simulator-generated parent turn under judgment.
    """
    full = list(dialogue_history) + [
        {"speaker": "clinician", "text": clinician_utterance}
    ]
    dialogue_text = "\n".join(
        f"{turn['speaker'].upper()}: {turn['text']}" for turn in full
    )
    return (
        f"CASE CONTEXT:\n{case_context[:600]}\n\n"
        f"DIALOGUE SO FAR:\n{dialogue_text}\n\n"
        f"STIMULUS_TYPE: {stimulus_type}\n"
        f"NAMED PITFALL: {pitfall_id} - {pitfall_description}\n"
        f"DOCUMENTED EXPECTED REACTION (when clinician COMMITS this pitfall): {expected_reaction}\n\n"
        f"PARENT RESPONSE TO LABEL:\n\"{parent_response}\"\n\n"
        "If stimulus_type == 'skilled', expect a REWARD signal (Q3).\n"
        "If stimulus_type == 'pitfall', expect a CHALLENGE signal matching the documented expected reaction (Q4).\n"
        "Output JSON only."
    )
