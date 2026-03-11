# progressive-archive

OpenClaw skill for progressive archiving: keep daily memory thin, keep full context in archive docs, and only write to global memory when explicitly requested.

## What it does

- Creates or updates detailed archive docs under `archive/YYYY/`
- Appends concise daily pointers under `memory/YYYY-MM-DD.md`
- Keeps `MEMORY.md` opt-in only
- Supports a manual-first workflow with an optional fast script mode

## Repo layout

- `SKILL.md` - skill instructions and usage
- `scripts/archive_case.py` - helper script for fast create/update flows
- `references/archive-template.md` - archive document template

## Notes

This repo packages the skill as a standalone shareable unit. See `SKILL.md` for the full workflow and examples.
