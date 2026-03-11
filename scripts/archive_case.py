#!/usr/bin/env python3
"""
Create or update a progressive archive entry:
- Detailed doc under archive/YYYY/
- Thin pointer in memory/YYYY-MM-DD.md (default)
- Optional thin pointer in MEMORY.md (only when explicitly enabled)

Default mode is auto:
- If a highly-overlapping archive exists, update it.
- Otherwise create a new archive doc.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


def slugify(text: str, max_len: int = 80) -> str:
    s = text.strip().lower()
    s = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", s, flags=re.UNICODE)
    s = re.sub(r"-{2,}", "-", s).strip("-_")
    if not s:
        s = datetime.now().strftime("%H%M%S")
    return s[:max_len]


def ensure_text_file(path: Path, initial: str = "") -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(initial, encoding="utf-8")
        return initial
    return path.read_text(encoding="utf-8")


def split_tag_list(raw: str) -> list[str]:
    return [x.strip() for x in raw.split(",") if x.strip()]


def merge_tags(existing: str, incoming: str) -> str:
    ex = split_tag_list(existing)
    inc = split_tag_list(incoming)
    merged: list[str] = []
    seen: set[str] = set()
    for t in ex + inc:
        if t not in seen:
            seen.add(t)
            merged.append(t)
    return ",".join(merged)


def tokenize_mixed(text: str) -> set[str]:
    s = (text or "").lower()
    latin = re.findall(r"[a-z0-9_]+", s)
    cjk = re.findall(r"[\u4e00-\u9fff]", s)
    return set(latin + cjk)


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa = set(a)
    sb = set(b)
    if not sa or not sb:
        return 0.0
    inter = len(sa & sb)
    union = len(sa | sb)
    return inter / union if union else 0.0


def list_archive_docs(workspace: Path) -> list[Path]:
    archive_root = workspace / "archive"
    if not archive_root.exists():
        return []
    return sorted(p for p in archive_root.rglob("*.md") if p.is_file())


def parse_archive_header(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        return {"title": "", "brief": "", "status": "", "tags": ""}

    title = ""
    brief = ""
    status = ""
    tags = ""

    m = re.search(r"^#\s+(.+)$", text, flags=re.MULTILINE)
    if m:
        title = m.group(1).strip()

    m = re.search(r"^-\s*简结论:\s*(.+)$", text, flags=re.MULTILINE)
    if m:
        brief = m.group(1).strip()

    m = re.search(r"^-\s*状态:\s*(.+)$", text, flags=re.MULTILINE)
    if m:
        status = m.group(1).strip()

    m = re.search(r"^-\s*标签:\s*(.+)$", text, flags=re.MULTILINE)
    if m:
        tags = m.group(1).strip()

    return {"title": title, "brief": brief, "status": status, "tags": tags}


def score_archive_candidate(title: str, brief: str, candidate: dict[str, str], filename_hint: str) -> float:
    q_title = tokenize_mixed(title)
    q_brief = tokenize_mixed(brief)

    cand_title = tokenize_mixed(candidate.get("title", "") + " " + filename_hint)
    cand_brief = tokenize_mixed(candidate.get("brief", ""))

    title_sim = jaccard(q_title, cand_title)
    brief_sim = jaccard(q_brief, cand_brief) if q_brief else 0.0

    # Title overlap is primary signal for "same case".
    return 0.8 * title_sim + 0.2 * brief_sim


def choose_archive_path(workspace: Path, date_str: str, title: str) -> Path:
    year = date_str[:4]
    base_dir = workspace / "archive" / year
    base_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(title)
    candidate = base_dir / f"{date_str}-{slug}.md"
    if not candidate.exists():
        return candidate
    i = 2
    while True:
        alt = base_dir / f"{date_str}-{slug}-{i}.md"
        if not alt.exists():
            return alt
        i += 1


def render_vars_block(vars_map: dict[str, Any] | None) -> str:
    payload = vars_map if isinstance(vars_map, dict) else {}
    return "```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```"


def upsert_markdown_section(text: str, heading: str, body: str) -> str:
    section = f"## {heading}\n{body.rstrip()}\n"
    pattern = re.compile(rf"(?ms)^##\s+{re.escape(heading)}\n.*?(?=^##\s+|\Z)")
    if pattern.search(text):
        return pattern.sub(section, text, count=1)

    marker = re.search(r"^##\s+更新记录\s*$", text, flags=re.MULTILINE)
    if marker:
        pos = marker.start()
        prefix = text[:pos].rstrip("\n") + "\n\n"
        suffix = text[pos:]
        return prefix + section + "\n" + suffix

    if not text.endswith("\n"):
        text += "\n"
    return text + "\n" + section


def build_archive_content(
    title: str,
    date_str: str,
    brief: str,
    status: str,
    tags: str,
    vars_map: dict[str, Any] | None,
) -> str:
    tags_display = tags if tags.strip() else "(none)"
    vars_block = render_vars_block(vars_map)
    return f"""# {title}

- 日期: {date_str}
- 状态: {status}
- 简结论: {brief}
- 标签: {tags_display}

## 背景与目标
- 

## 前因后果（时间线）
- 

## 关键过程与证据
- 

## 任务变量清单（可直接复现）
{vars_block}

## 决策与理由
- 

## 当前进度
- 

## 后续动作
- [ ] 

## 备注
- 
"""


def update_archive_content(
    existing: str,
    *,
    title: str,
    brief: str,
    status: str,
    tags: str,
    vars_map: dict[str, Any] | None,
    now_str: str,
) -> str:
    text = existing

    # Keep original title to avoid abrupt topic rename unless empty.
    if not re.search(r"^#\s+.+$", text, flags=re.MULTILINE):
        text = f"# {title}\n\n" + text

    # Upsert status / brief / tags in header area.
    def replace_or_insert(pattern: str, replacement: str) -> None:
        nonlocal text
        if re.search(pattern, text, flags=re.MULTILINE):
            text = re.sub(pattern, replacement, text, count=1, flags=re.MULTILINE)
        else:
            # Insert after first heading
            m = re.search(r"^#\s+.+$", text, flags=re.MULTILINE)
            if m:
                pos = m.end()
                text = text[:pos] + "\n" + replacement + text[pos:]
            else:
                text = replacement + "\n" + text

    replace_or_insert(r"^-\s*状态:\s*.*$", f"- 状态: {status}")
    replace_or_insert(r"^-\s*简结论:\s*.*$", f"- 简结论: {brief}")

    m_tags = re.search(r"^-\s*标签:\s*(.*)$", text, flags=re.MULTILINE)
    if m_tags:
        merged = merge_tags(m_tags.group(1).strip(), tags)
        merged_display = merged if merged else "(none)"
        text = re.sub(r"^-\s*标签:\s*.*$", f"- 标签: {merged_display}", text, count=1, flags=re.MULTILINE)
    else:
        tags_display = tags.strip() if tags.strip() else "(none)"
        replace_or_insert(r"$^", f"- 标签: {tags_display}")

    vars_block = render_vars_block(vars_map)
    text = upsert_markdown_section(text, "任务变量清单（可直接复现）", vars_block)

    update_heading = "## 更新记录"
    if update_heading not in text:
        if not text.endswith("\n"):
            text += "\n"
        text += f"\n{update_heading}\n"

    vars_desc = "(none)"
    if isinstance(vars_map, dict) and vars_map:
        vars_desc = ",".join(sorted(vars_map.keys()))

    block = (
        f"\n### {now_str}\n"
        f"- 输入标题: {title}\n"
        f"- 新结论: {brief}\n"
        f"- 状态更新: {status}\n"
        f"- 标签补充: {tags if tags.strip() else '(none)'}\n"
        f"- 变量更新: {vars_desc}\n"
        f"- 说明: 自动归档更新（命中相似主题）\n"
    )
    text += block

    return text


def upsert_memory_pointer(memory_file: Path, *, date_str: str, brief: str, archive_rel: str) -> bool:
    text = ensure_text_file(memory_file, "# MEMORY.md\n\n")
    lines = text.splitlines()
    new_line = f"- [{date_str}] 结论：{brief} ｜ 详情：{archive_rel}"

    idx = -1
    for i, ln in enumerate(lines):
        if archive_rel in ln and "详情：" in ln:
            idx = i
            break

    changed = False
    if idx >= 0:
        if lines[idx] != new_line:
            lines[idx] = new_line
            changed = True
    else:
        if lines and lines[-1] != "":
            lines.append("")
        lines.append(new_line)
        changed = True

    if changed:
        memory_file.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")
    return changed


def append_daily_pointer(daily_file: Path, *, brief: str, archive_rel: str) -> bool:
    text = ensure_text_file(daily_file, f"# {daily_file.stem}\n\n")
    line = f"- [ARCHIVE] {brief} -> {archive_rel}"
    if line in text:
        return False
    if text and not text.endswith("\n"):
        text += "\n"
    text += line + "\n"
    daily_file.write_text(text, encoding="utf-8")
    return True


@dataclass
class ArchiveResult:
    archive_abs: Path
    archive_rel: str
    action: str
    memory_updated: bool
    daily_memory_updated: bool
    matched_score: float | None = None


def parse_vars_payload(vars_json: str, vars_file: str, workspace: Path) -> dict[str, Any]:
    payload: Any = {}

    if vars_json.strip():
        payload = json.loads(vars_json)
    elif vars_file.strip():
        p = Path(vars_file).expanduser()
        if not p.is_absolute():
            p = (workspace / p).resolve()
        payload = json.loads(p.read_text(encoding="utf-8"))

    if payload in (None, ""):
        return {}
    if not isinstance(payload, dict):
        raise ValueError("vars payload must be a JSON object")
    return payload


def resolve_target_archive(
    *,
    workspace: Path,
    title: str,
    brief: str,
    mode: str,
    date_str: str,
    target: str,
    overlap_threshold: float,
) -> tuple[Path, str, float | None]:
    if target:
        p = (workspace / target).resolve() if not Path(target).is_absolute() else Path(target).resolve()
        if not p.exists():
            raise FileNotFoundError(f"target archive not found: {target}")
        return p, "update", None

    if mode == "create":
        return choose_archive_path(workspace, date_str, title), "create", None

    docs = list_archive_docs(workspace)
    best_path: Path | None = None
    best_score = 0.0

    for p in docs:
        meta = parse_archive_header(p)
        filename_hint = p.stem
        score = score_archive_candidate(title, brief, meta, filename_hint)
        if score > best_score:
            best_score = score
            best_path = p

    if mode == "update":
        if not best_path or best_score < overlap_threshold:
            raise RuntimeError(
                f"no archive overlapped enough for update (best={best_score:.3f}, threshold={overlap_threshold:.3f})"
            )
        return best_path, "update", best_score

    # auto mode
    if best_path and best_score >= overlap_threshold:
        return best_path, "update", best_score
    return choose_archive_path(workspace, date_str, title), "create", best_score


def archive_case(
    workspace: Path,
    title: str,
    brief: str,
    status: str,
    tags: str,
    vars_map: dict[str, Any],
    date_str: str,
    mode: str,
    target: str,
    overlap_threshold: float,
    write_global_memory: bool,
) -> ArchiveResult:
    archive_path, action, matched_score = resolve_target_archive(
        workspace=workspace,
        title=title,
        brief=brief,
        mode=mode,
        date_str=date_str,
        target=target,
        overlap_threshold=overlap_threshold,
    )

    if action == "create":
        archive_path.write_text(
            build_archive_content(
                title=title,
                date_str=date_str,
                brief=brief,
                status=status,
                tags=tags,
                vars_map=vars_map,
            ),
            encoding="utf-8",
        )
    else:
        existing = ensure_text_file(archive_path)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        updated = update_archive_content(
            existing,
            title=title,
            brief=brief,
            status=status,
            tags=tags,
            vars_map=vars_map,
            now_str=now_str,
        )
        archive_path.write_text(updated, encoding="utf-8")

    archive_rel = str(archive_path.resolve().relative_to(workspace))

    memory_updated = False
    if write_global_memory:
        memory_file = workspace / "MEMORY.md"
        memory_updated = upsert_memory_pointer(memory_file, date_str=date_str, brief=brief, archive_rel=archive_rel)

    daily_file = workspace / "memory" / f"{date_str}.md"
    daily_updated = append_daily_pointer(daily_file, brief=brief, archive_rel=archive_rel)

    return ArchiveResult(
        archive_abs=archive_path,
        archive_rel=archive_rel,
        action=action,
        memory_updated=memory_updated,
        daily_memory_updated=daily_updated,
        matched_score=matched_score,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create/update detailed archive doc + daily memory pointer (optional global memory pointer)."
    )
    parser.add_argument("--workspace", default=".", help="Workspace root path")
    parser.add_argument("--title", required=True, help="Archive title")
    parser.add_argument("--brief", required=True, help="One-line durable conclusion")
    parser.add_argument("--status", default="active", help="Archive status (active/done/paused)")
    parser.add_argument("--tags", default="", help="Comma-separated tags")
    parser.add_argument("--date", default="", help="Date YYYY-MM-DD (default: today)")
    parser.add_argument("--mode", choices=["auto", "create", "update"], default="auto", help="Archive mode")
    parser.add_argument("--target", default="", help="Existing archive path to force update")
    parser.add_argument("--vars-json", default="", help="JSON object string for task variables")
    parser.add_argument("--vars-file", default="", help="JSON file path for task variables")
    parser.add_argument(
        "--overlap-threshold",
        type=float,
        default=0.36,
        help="Similarity threshold for auto/update matching (0~1)",
    )
    parser.add_argument(
        "--write-global-memory",
        action="store_true",
        help="Also write one-line pointer to MEMORY.md (default: off)",
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    date_str = args.date.strip() or datetime.now().strftime("%Y-%m-%d")
    vars_map = parse_vars_payload(args.vars_json, args.vars_file, workspace)

    result = archive_case(
        workspace=workspace,
        title=args.title.strip(),
        brief=args.brief.strip(),
        status=args.status.strip() or "active",
        tags=args.tags.strip(),
        vars_map=vars_map,
        date_str=date_str,
        mode=args.mode,
        target=args.target.strip(),
        overlap_threshold=max(0.0, min(1.0, args.overlap_threshold)),
        write_global_memory=bool(args.write_global_memory),
    )

    payload = {
        "ok": True,
        "action": result.action,
        "archivePath": result.archive_rel,
        "archiveAbsolutePath": str(result.archive_abs),
        "memoryUpdated": result.memory_updated,
        "dailyMemoryUpdated": result.daily_memory_updated,
        "matchedScore": result.matched_score,
        "varsKeys": sorted(vars_map.keys()),
    }
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
