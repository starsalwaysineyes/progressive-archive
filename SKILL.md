---
name: progressive-archive
description: Progressive archive workflow for 归档/存档/沉淀 requests. Default behavior is manual archive updates (human-readable, low-risk) with concise daily memory pointers only. Write to global memory (MEMORY.md) only when the user explicitly asks for it. Use script mode only when user explicitly says 快速归档.
metadata: { "openclaw": { "emoji": "🗂️", "requires": { "bins": ["python3"] } } }
---

# progressive-archive

Use two-layer storage with **daily-first memory**:

1) **Thin daily memory layer** (default)
- `memory/YYYY-MM-DD.md`: one-line conclusion + archive path pointer.

2) **Thick archive layer** (full context)
- `archive/YYYY/YYYY-MM-DD-<slug>.md`: background, timeline, evidence, decisions, progress, next actions.

3) **Global memory layer** (optional)
- `MEMORY.md` is long-term global memory.
- Write to `MEMORY.md` **only when user explicitly asks** (e.g. “写入全局记忆/长期记忆”).

## Policy (important)

- **Default = manual archive flow** (preferred).
- **Script is optional** and used only when user explicitly asks for speed (e.g. “快速归档”).
- Do not stuff global memory with archive details by default.
- When user asks for stable recall/replay, archive must include a **task variable manifest** (server, account, credential, key path/key, config, command flags).
- Sensitive values are included only when user explicitly requests full-variable retention; otherwise prefer value source/path + fingerprint.

## Manual flow (default)

1. Clarify title + one-line conclusion.
2. Decide target archive file:
   - continuation topic → update existing archive file
   - new topic → create new archive file
3. Collect and write a **task variable manifest** (at least: endpoint, account, auth, key material/path, config, exact runnable command).
4. Edit archive file manually (full details + variable manifest).
5. Update memory pointers manually:
   - Always update `memory/YYYY-MM-DD.md` (daily pointer)
   - Update `MEMORY.md` only if user explicitly asks
6. Reply with concise conclusion + archive path.

## Quick flow (only when user asks “快速归档”)

Use script for fast create/update:

```bash
python3 {baseDir}/scripts/archive_case.py \
  --workspace <workspace-root> \
  --title "<归档标题>" \
  --brief "<一句话结论>" \
  --status "active" \
  --mode auto \
  --vars-json '{"server":"x.x.x.x","user":"alice","password":"***","keyPath":"~/.ssh/id_x","config":{"proxy":"..."}}'
```

Force update known archive:

```bash
python3 {baseDir}/scripts/archive_case.py \
  --workspace <workspace-root> \
  --title "<归档标题>" \
  --brief "<一句话结论>" \
  --status "active" \
  --mode update \
  --target "archive/YYYY/YYYY-MM-DD-xxx.md" \
  --vars-json '{"server":"x.x.x.x","user":"alice","password":"***","keyPath":"~/.ssh/id_x","config":{"proxy":"..."}}'
```

Write global memory pointer only when explicitly requested:

```bash
python3 {baseDir}/scripts/archive_case.py \
  ... \
  --write-global-memory
```

## Matching behavior (script mode)

- `--mode auto`: update existing archive when overlap >= threshold; else create new.
- Default threshold: `0.36` (`--overlap-threshold` adjustable).

## Quality bar

- `brief` <= 120 chars when possible.
- Daily memory stays thin; one-line pointer is enough.
- `MEMORY.md` stays thinner and slower-growing; do not update unless explicitly requested.
- Archive doc should be self-contained.
- For replay-critical tasks, variable manifest must be complete enough to run once copied.
- Do not store secrets unless user explicitly asks.
