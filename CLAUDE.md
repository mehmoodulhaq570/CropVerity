# crop-yield-baseline

Open baseline for Punjab district wheat yield, 2008–2025. Plan: `PLAN.md`. Session notes: `.claude/session.md`.

## Rules
- Commit at the end of every finished phase (see phases in `.claude/session.md`). One commit per phase, message `Phase N: <what was done>`. Do not push unless asked.
- Do not commit `.claude/` (personal notes) or anything under `data/raw/`.
- Python env: `.venv/` in the repo (`.venv/Scripts/python.exe`). Run scripts from the repo root as modules, e.g. `python -m src.download.wheat_yield`.
- Raw data goes to `data/raw/` on D:. Small final outputs in `data/processed/` are tracked (see `.gitignore`).
- Only data up to 31 March of each season is used as model input.
