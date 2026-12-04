# Evals

Small behaviour checks: does a model, given the global rules and root preferences, answer the way the preferences say?

- One file per case in `prompts/`, each with `## Prompt` (sent as the user message) and `## Good answer` (grading criteria).
- Run: `python3 scripts/run_evals.py --models free code --prompts "0*"`. Needs `OPENROUTER_API_KEY` and model IDs in `models/routing.yaml` (or pass full IDs such as `vendor/model`).
- Results go to `evals/results/<date>/<model-slug>/<prompt>.md` (gitignored), with the answer, the criteria and token usage next to each other.
- Grading is manual: read the answer against `## Good answer`.
- Add a case when a preference is added or a recurring failure shows up in feedback.md.
