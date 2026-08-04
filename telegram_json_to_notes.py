"""
Convert Telegram JSON exports into compact, thread-aware Markdown notes.

For every Telegram export JSON found in the selected source:
1. Keep ordinary Telegram messages and discard service events.
2. Preserve chronological order.
3. Nest replies below the messages they reply to.
4. Group root messages by day.
5. Name the output after the JSON's top-level "name" field.
6. Delete the source JSON only after the Markdown file is written successfully.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


DEFAULT_TELEGRAM_EXPORT_ROOT = Path.home() / "Downloads" / "Telegram Desktop"
DEFAULT_OUTPUT_FOLDER = Path.home() / "Downloads" / "tg exports"
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


@dataclass
class Note:
    message_id: int
    timestamp: datetime
    sender: str
    text: str
    reply_to_id: int | None = None
    replies: list["Note"] = field(default_factory=list)
    missing_parent: bool = False


def parse_timestamp(message: dict[str, Any]) -> datetime:
    """Parse Telegram's ISO timestamp, with Unix time as a fallback."""
    raw_date = message.get("date")
    if isinstance(raw_date, str) and raw_date.strip():
        try:
            return datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
        except ValueError:
            pass

    raw_unix = message.get("date_unixtime")
    if raw_unix is not None:
        try:
            return datetime.fromtimestamp(int(raw_unix))
        except (TypeError, ValueError, OSError):
            pass

    raise ValueError(f"Message {message.get('id', '?')} has no valid timestamp")


def flatten_telegram_text(value: Any) -> str:
    """
    Telegram exports text either as a string or as a list containing strings
    and dictionaries such as {"type": "link", "text": "..."}.
    """
    if isinstance(value, str):
        return value

    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                item_text = item.get("text")
                if isinstance(item_text, str):
                    parts.append(item_text)
        return "".join(parts)

    return ""


def normalize_text(value: Any) -> str:
    """Normalize line endings and surrounding whitespace without rewriting content."""
    text = flatten_telegram_text(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]

    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()

    return "\n".join(lines)


def load_notes(export: dict[str, Any]) -> list[Note]:
    notes: list[Note] = []

    for raw in export.get("messages", []):
        if not isinstance(raw, dict) or raw.get("type") != "message":
            continue

        text = normalize_text(raw.get("text", ""))
        if not text:
            continue

        try:
            message_id = int(raw["id"])
            timestamp = parse_timestamp(raw)
        except (KeyError, TypeError, ValueError):
            continue

        reply_to = raw.get("reply_to_message_id")
        try:
            reply_to_id = int(reply_to) if reply_to is not None else None
        except (TypeError, ValueError):
            reply_to_id = None

        sender = str(raw.get("from") or raw.get("actor") or "Unknown")

        notes.append(
            Note(
                message_id=message_id,
                timestamp=timestamp,
                sender=sender,
                text=text,
                reply_to_id=reply_to_id,
            )
        )

    notes.sort(key=lambda note: (note.timestamp, note.message_id))
    return notes


def build_reply_forest(notes: list[Note]) -> list[Note]:
    by_id = {note.message_id: note for note in notes}
    roots: list[Note] = []

    for note in notes:
        parent = by_id.get(note.reply_to_id) if note.reply_to_id is not None else None

        if parent is not None and parent.message_id != note.message_id:
            parent.replies.append(note)
        else:
            if note.reply_to_id is not None:
                note.missing_parent = True
            roots.append(note)

    for note in notes:
        note.replies.sort(key=lambda child: (child.timestamp, child.message_id))

    roots.sort(key=lambda root: (root.timestamp, root.message_id))
    return roots


def render_note(
    note: Note,
    *,
    depth: int,
    root_date: str,
    show_authors: bool,
    ancestry: set[int],
) -> list[str]:
    indent = "  " * depth
    prefix_parts: list[str] = []

    if note.missing_parent:
        prefix_parts.append("[reply context unavailable]")

    note_date = note.timestamp.date().isoformat()
    if depth > 0 and note_date != root_date:
        prefix_parts.append(f"[{note_date}]")

    if show_authors:
        prefix_parts.append(f"{note.sender}:")

    text_lines = note.text.split("\n") or [""]
    first_line = " ".join(prefix_parts + [text_lines[0]]).strip()

    output = [f"{indent}- {first_line}"]
    continuation_indent = indent + "  "
    output.extend(f"{continuation_indent}{line}" for line in text_lines[1:])

    next_ancestry = set(ancestry)
    next_ancestry.add(note.message_id)

    for reply in note.replies:
        if reply.message_id in next_ancestry:
            output.append(f"{indent}  - [cyclic reply omitted]")
            continue

        output.extend(
            render_note(
                reply,
                depth=depth + 1,
                root_date=root_date,
                show_authors=show_authors,
                ancestry=next_ancestry,
            )
        )

    return output


def render_markdown(export: dict[str, Any], source_path: Path) -> str:
    notes = load_notes(export)
    roots = build_reply_forest(notes)

    title = str(export.get("name") or source_path.stem).strip() or source_path.stem
    senders = {note.sender for note in notes}
    show_authors = len(senders) > 1

    lines = [f"# {title} notes", ""]
    current_date: str | None = None

    for root in roots:
        root_date = root.timestamp.date().isoformat()

        if root_date != current_date:
            if current_date is not None:
                lines.append("")
            lines.extend([f"## {root_date}", ""])
            current_date = root_date

        lines.extend(
            render_note(
                root,
                depth=0,
                root_date=root_date,
                show_authors=show_authors,
                ancestry=set(),
            )
        )

    if not roots:
        lines.append("_No text messages found._")

    return "\n".join(lines).rstrip() + "\n"


def sanitize_windows_filename(name: str, fallback: str) -> str:
    """Return a filename-safe version of a Telegram chat name."""
    name = name.strip() or fallback
    name = re.sub(r'[<>:"/\\|?*\x00-\x1F]', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    name = name.rstrip(". ")

    if not name:
        name = fallback

    if name.upper() in WINDOWS_RESERVED_NAMES:
        name = f"_{name}"

    # Leave room for ".md" and possible numeric suffixes.
    return name[:220].rstrip(". ") or fallback


def choose_output_path(folder: Path, base_name: str, claimed: set[Path]) -> Path:
    """
    Use <name>.md. If it already exists or another export claims the same name,
    use <name> (2).md, <name> (3).md, and so on.
    """
    candidate = folder / f"{base_name}.md"
    counter = 2

    while candidate.exists() or candidate in claimed:
        candidate = folder / f"{base_name} ({counter}).md"
        counter += 1

    claimed.add(candidate)
    return candidate


def process_file(
    json_path: Path,
    *,
    output_folder: Path,
    keep_json: bool,
    claimed_outputs: set[Path],
) -> tuple[bool, str]:
    temp_path: Path | None = None

    try:
        with json_path.open("r", encoding="utf-8-sig") as handle:
            export = json.load(handle)

        if not isinstance(export, dict):
            raise ValueError("Top-level JSON value is not an object")

        raw_name = str(export.get("name") or "").strip()
        safe_name = sanitize_windows_filename(raw_name, json_path.stem)
        markdown_path = choose_output_path(output_folder, safe_name, claimed_outputs)
        temp_path = markdown_path.with_name(markdown_path.name + ".tmp")

        markdown = render_markdown(export, json_path)

        with temp_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(markdown)
            handle.flush()
            os.fsync(handle.fileno())

        # Atomic finalization prevents a partially written Markdown file.
        os.replace(temp_path, markdown_path)

        if not keep_json:
            # Delete only after the final Markdown file exists successfully.
            json_path.unlink()

        action = "source kept" if keep_json else "source deleted"
        return True, f"OK: {json_path.name} -> {markdown_path.name}; {action}"

    except Exception as exc:
        if temp_path is not None:
            try:
                if temp_path.exists():
                    temp_path.unlink()
            except OSError:
                pass

        return False, f"FAILED: {json_path.name}: {exc}"


def newest_export_folder(export_root: Path) -> Path | None:
    """Return the most recently modified ChatExport_* folder, if one exists."""
    if not export_root.is_dir():
        return None

    candidates = [
        path for path in export_root.glob("ChatExport_*")
        if path.is_dir()
    ]
    if not candidates:
        return None

    return max(candidates, key=lambda path: path.stat().st_mtime)


def resolve_source(source: Path | None) -> tuple[Path, list[Path]]:
    """Resolve a JSON file or folder into the JSON files to process."""
    if source is None:
        detected = newest_export_folder(DEFAULT_TELEGRAM_EXPORT_ROOT)
        if detected is None:
            raise FileNotFoundError(
                "No ChatExport_* folder found under "
                f"{DEFAULT_TELEGRAM_EXPORT_ROOT}"
            )
        source = detected

    source = source.expanduser()

    if source.is_file():
        if source.suffix.lower() != ".json":
            raise ValueError(f"Source file is not JSON: {source}")
        return source.parent, [source]

    if not source.is_dir():
        raise FileNotFoundError(f"Source does not exist: {source}")

    preferred = source / "result.json"
    if preferred.is_file():
        return source, [preferred]

    json_files = sorted(
        (path for path in source.glob("*.json") if path.is_file()),
        key=lambda path: path.name.lower(),
    )
    return source, json_files


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert Telegram JSON exports into thread-aware Markdown notes."
    )
    parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        help=(
            "Telegram result.json file or ChatExport_* folder. "
            "If omitted, use the newest ChatExport_* folder under "
            f"{DEFAULT_TELEGRAM_EXPORT_ROOT}."
        ),
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_FOLDER,
        help=f"Folder for generated Markdown files (default: {DEFAULT_OUTPUT_FOLDER})",
    )
    parser.add_argument(
        "--keep-json",
        action="store_true",
        help="Keep source JSON files instead of deleting them after successful conversion.",
    )
    args = parser.parse_args()

    try:
        source_folder, json_files = resolve_source(args.source)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if not json_files:
        print(f"No .json files found in: {source_folder}")
        return 0

    output_folder = args.output_dir.expanduser()
    try:
        output_folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"ERROR: Could not create output folder {output_folder}: {exc}", file=sys.stderr)
        return 1

    claimed_outputs: set[Path] = set()
    failures = 0

    print(f"Source: {source_folder}")
    print(f"Output: {output_folder}")
    print()

    for json_path in json_files:
        success, message = process_file(
            json_path,
            output_folder=output_folder,
            keep_json=args.keep_json,
            claimed_outputs=claimed_outputs,
        )
        print(message)
        if not success:
            failures += 1

    print()
    print(
        f"Finished: {len(json_files) - failures} succeeded, "
        f"{failures} failed."
    )

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())