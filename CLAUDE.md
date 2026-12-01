# crop-yield-baseline

Open baseline for Punjab district wheat yield, 2008–2025. Plan: `PLAN.md`. Session notes: `.claude/session.md`.

Location: `D:/Projects/Agriculture-Researchletter/Mozilla_loi/crop-yield-baseline` (moved 2026-12-01). It is its own git repo inside the research repo, which gitignores it. This baseline is the "progress so far" evidence for the Mozilla LOI (outline: `../mozilla-loi-outline.md`, due 17 Dec 2026) and groundwork for FieldProof (`../../Field_proof/`).

## Rules
- Commit at the end of every finished phase (see phases in `.claude/session.md`). One commit per phase, message `Phase N: <what was done>`. Do not push unless asked.
- Do not commit `.claude/` (personal notes) or anything under `data/raw/`.
- Python env: `.venv/` in the repo (`.venv/Scripts/python.exe`). Run scripts from the repo root as modules, e.g. `python -m src.download.wheat_yield`. If a `.venv/Scripts/*.exe` launcher fails (old path from before the move), use `python -m <tool>`.
- Raw data goes to `data/raw/` on D:. Small final outputs in `data/processed/` are tracked (see `.gitignore`).
- Only data up to 31 March of each season is used as model input.
