#!/usr/bin/env python3
"""Scan Thai text for conservative, known proofreading issues."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any


DEFAULT_REFERENCE = (
    Path(__file__).resolve().parents[1] / "references" / "common-errors.tsv"
)
THAI_REPEAT_RE = re.compile(r"([\u0E00-\u0E7F]{2,})(?:\s+)\1")
THAI_ADJACENT_REPEAT_RE = re.compile(r"([\u0E00-\u0E7F]{2,8})\1")


def read_text(path: str | None) -> str:
    if not path or path == "-":
        return sys.stdin.read()

    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def load_patterns(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        patterns: list[dict[str, str]] = []
        for row in reader:
            wrong = (row.get("wrong") or "").strip()
            correction = (row.get("correction") or "").strip()
            if not wrong or not correction:
                continue
            patterns.append(
                {
                    "wrong": wrong,
                    "correction": correction,
                    "note": (row.get("note") or "").strip(),
                    "confidence": (row.get("confidence") or "medium").strip(),
                }
            )
    return sorted(patterns, key=lambda item: len(item["wrong"]), reverse=True)


def overlaps(span: tuple[int, int], spans: list[tuple[int, int]]) -> bool:
    start, end = span
    return any(start < used_end and end > used_start for used_start, used_end in spans)


def context_for(line: str, start: int, end: int, radius: int = 28) -> str:
    left = max(0, start - radius)
    right = min(len(line), end + radius)
    prefix = "..." if left else ""
    suffix = "..." if right < len(line) else ""
    return f"{prefix}{line[left:right]}{suffix}"


def scan(text: str, patterns: list[dict[str, str]]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    used_by_line: dict[int, list[tuple[int, int]]] = {}

    for line_no, line in enumerate(text.splitlines(), start=1):
        used_spans = used_by_line.setdefault(line_no, [])
        for pattern in patterns:
            for match in re.finditer(re.escape(pattern["wrong"]), line):
                span = match.span()
                if overlaps(span, used_spans):
                    continue
                used_spans.append(span)
                issues.append(
                    {
                        "type": "known-error",
                        "line": line_no,
                        "column": match.start() + 1,
                        "found": match.group(0),
                        "suggestion": pattern["correction"],
                        "confidence": pattern["confidence"],
                        "note": pattern["note"],
                        "context": context_for(line, *span),
                    }
                )

        for match in THAI_REPEAT_RE.finditer(line):
            span = match.span()
            if overlaps(span, used_spans):
                continue
            used_spans.append(span)
            issues.append(
                {
                    "type": "repeated-word",
                    "line": line_no,
                    "column": match.start() + 1,
                    "found": match.group(0),
                    "suggestion": match.group(1),
                    "confidence": "medium",
                    "note": "คำไทยซ้ำติดกัน อาจเป็นคำตกหรือพิมพ์ซ้ำ",
                    "context": context_for(line, *span),
                }
            )

        for match in THAI_ADJACENT_REPEAT_RE.finditer(line):
            span = match.span()
            if overlaps(span, used_spans):
                continue
            issues.append(
                {
                    "type": "adjacent-repeated-word",
                    "line": line_no,
                    "column": match.start() + 1,
                    "found": match.group(0),
                    "suggestion": match.group(1),
                    "confidence": "medium",
                    "note": "คำไทยซ้ำติดกัน ควรตรวจว่าเป็นคำซ้ำที่ตั้งใจหรือพิมพ์ซ้ำ",
                    "context": context_for(line, *span),
                }
            )

    return sorted(issues, key=lambda item: (item["line"], item["column"], item["type"]))


def md_escape(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def print_markdown(issues: list[dict[str, Any]]) -> None:
    if not issues:
        print("No deterministic issues found. Continue semantic proofreading manually.")
        return

    print("| line | col | found | suggestion | confidence | note | context |")
    print("|---:|---:|---|---|---|---|---|")
    for issue in issues:
        print(
            "| {line} | {column} | {found} | {suggestion} | {confidence} | {note} | {context} |".format(
                line=issue["line"],
                column=issue["column"],
                found=md_escape(issue["found"]),
                suggestion=md_escape(issue["suggestion"]),
                confidence=md_escape(issue["confidence"]),
                note=md_escape(issue["note"]),
                context=md_escape(issue["context"]),
            )
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scan Thai text for conservative known proofreading issues."
    )
    parser.add_argument("path", nargs="?", help="Text/Markdown file path, or '-' for stdin")
    parser.add_argument(
        "--reference",
        default=str(DEFAULT_REFERENCE),
        help="TSV file with wrong, correction, note, confidence columns",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format",
    )
    args = parser.parse_args()

    text = read_text(args.path)
    patterns = load_patterns(Path(args.reference))
    issues = scan(text, patterns)

    if args.format == "json":
        print(json.dumps(issues, ensure_ascii=False, indent=2))
    else:
        print_markdown(issues)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
