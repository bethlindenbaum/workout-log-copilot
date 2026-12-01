# Workout Log Data

`smoke.json` contains annotated development examples. Each case has an ID, a default unit (including null for no preference), and a sequence of turns. A turn includes a user message, the entire expected workout state after that message, and a flag indicating whether the app should ask a question.

For a held-out test set, group examples by scenario family or writing style before splitting. Keep near-duplicate paraphrases in the same split. Review target labels independently of model output, and confirm that a clarification leaves the prior state intact. Add varied examples of explicit and missing units, several possible edit targets, exercise aliases, and changes to one set among several similar sets. Save train, validation, and test corpora separately from these smoke fixtures.
