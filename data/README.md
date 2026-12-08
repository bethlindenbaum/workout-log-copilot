# Workout Log Data

`smoke.json` contains annotated development examples. Each case has an ID, a default unit (including null for no preference), and a sequence of turns. A turn includes a user message, the entire expected workout state after that message, and a flag indicating whether the app should ask a question.

For a held-out test set, group examples by scenario family or writing style before splitting. Keep near-duplicate paraphrases in the same split. Review target labels independently of model output, and confirm that a clarification leaves the prior state intact. Add varied examples of explicit and missing units, several possible edit targets, exercise aliases, and changes to one set among several similar sets. Save train, validation, and test corpora separately from these smoke fixtures.

## Final experiment corpus

| File | Purpose | Size |
|---|---|---:|
| `smoke.json` | Development regression conversations drawn from app behavior and earlier bugs | 52 turns |
| `evaluation.json` | Fixed synthetic comparison set with expected table and clarification state | 24 conversations, 41 turns |
| `train.jsonl` | Synthetic instruction-response data for masked-prompt LoRA | 36 examples |
| `valid.jsonl` | Separate synthetic instruction-response data for checkpoint selection | 8 examples |

The evaluation turns use examples written without model predictions. They cover shorthand, conversational wording, corrections, missing units or loads, multi-exercise entries, and read-only conversation. All configurations replay the same fixtures. Annotation treats unweighted bodyweight as zero load with unit `bodyweight`, uses canonical names for catalog exercises, and expects the table to stay unchanged when information is missing. A cancellation clears the pending entry. Cases remain whole when evaluated.

The training and validation labels are explicit JSON actions authored in `build_training.py` with Codex assistance. Similar phrasings and canonical exercises occur within the task, but the final evaluation conversations were held out from adapter training and checkpoint selection. Run `python -m data.build_training` from the repository root to regenerate both JSONL files.
