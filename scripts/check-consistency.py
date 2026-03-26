#!/usr/bin/env python3
import argparse
import difflib
import os
import pathlib
import shutil
import sys
import tempfile
from typing import List, Optional, Tuple


LATEX_EXTENSIONS = {
    ".tex",
    ".ltx",
    ".sty",
    ".cls",
    ".bib",
}


def detect_type(path: pathlib.Path, override: Optional[str]) -> str:
    if override and override != "auto":
        return override
    if path.suffix.lower() in LATEX_EXTENSIONS:
        return "latex"
    return "text"


def normalize_with_map_text(text: str) -> Tuple[str, List[Tuple[int, int]]]:
    normalized: List[str] = []
    index_map: List[Tuple[int, int]] = []
    line = 1
    col = 1
    for ch in text.replace("\r\n", "\n").replace("\r", "\n"):
        if ch == "\n":
            line += 1
            col = 1
            continue
        normalized.append(ch)
        index_map.append((line, col))
        col += 1
    return "".join(normalized), index_map


def normalize_with_map_latex(text: str) -> Tuple[str, List[Tuple[int, int]]]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized: List[str] = []
    index_map: List[Tuple[int, int]] = []
    lines = text.split("\n")
    line_no = 1
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith("%"):
            indent_len = len(line) - len(stripped)
            for i in range(indent_len):
                normalized.append(line[i])
                index_map.append((line_no, i + 1))
            idx = indent_len
            if idx < len(line) and line[idx] == "%":
                idx += 1
            while idx < len(line) and line[idx] in " \t":
                idx += 1
            for i in range(idx, len(line)):
                normalized.append(line[i])
                index_map.append((line_no, i + 1))
        else:
            for i, ch in enumerate(line):
                normalized.append(ch)
                index_map.append((line_no, i + 1))
        line_no += 1
    return "".join(normalized), index_map


def snippet(text: str, start: int, end: int, window: int = 40) -> str:
    left = max(0, start - window)
    right = min(len(text), end + window)
    return text[left:right]


def strip_spaces(value: str) -> str:
    return value.replace(" ", "").replace("\t", "")


def alnum_only(value: str) -> str:
    return "".join(ch for ch in value if ch.isalnum())


def hint_for_change(tag: str, a_seg: str, b_seg: str, file_type: str) -> str:
    hints: List[str] = []
    if tag == "insert":
        hints.append("Output has extra text; remove the inserted content.")
    elif tag == "delete":
        hints.append("Output is missing text; restore the deleted content.")
    else:
        hints.append("Output changed text; restore original characters.")

    if strip_spaces(a_seg) == strip_spaces(b_seg) and a_seg != b_seg:
        hints.append("Whitespace changed; SemBr must not alter spaces/tabs.")
    if a_seg.lower() == b_seg.lower() and a_seg != b_seg:
        hints.append("Case changed; preserve original capitalization.")
    if alnum_only(a_seg) == alnum_only(b_seg) and a_seg != b_seg:
        hints.append("Punctuation/symbols changed; preserve originals.")
    if a_seg.endswith(" ") or b_seg.startswith(" "):
        hints.append("Check for missing/extra spaces at line joins.")
    if file_type == "latex" and ("\\" in a_seg or "\\" in b_seg):
        hints.append("Check LaTeX commands/escapes; only line breaks may change.")
    if file_type == "latex" and ("{" in a_seg or "}" in b_seg):
        hints.append("Check LaTeX brace groups; content must stay identical.")
    return " ".join(hints)


def index_to_line_col(index: int, mapping: List[Tuple[int, int]]) -> Tuple[int, int]:
    if not mapping:
        return (1, 1)
    if index <= 0:
        return mapping[0]
    if index >= len(mapping):
        return mapping[-1]
    return mapping[index]


def replace_file(target: pathlib.Path, content: str) -> None:
    temp_path = target.with_name(f".{target.name}.sembr.tmp")
    temp_path.write_text(content, encoding="utf-8")
    os.replace(temp_path, target)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Compare input/output for SemBr consistency, ignoring line breaks. "
            "For LaTeX, line-start '%' prefixes and the whitespace after them "
            "are ignored."
        )
    )
    parser.add_argument("input", type=pathlib.Path, help="Original input file.")
    parser.add_argument("output", type=pathlib.Path, help="SemBr output file.")
    parser.add_argument(
        "--type",
        choices=["auto", "text", "latex"],
        default="auto",
        help="File type for normalization (default: auto).",
    )
    parser.add_argument(
        "--target",
        type=pathlib.Path,
        default=None,
        help="Optional target file to replace with the checked output.",
    )
    parser.add_argument(
        "--keep-temp",
        action="store_true",
        help="Keep the temporary working directory.",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 2
    if not args.output.exists():
        print(f"Output file not found: {args.output}", file=sys.stderr)
        return 2

    temp_dir = pathlib.Path(tempfile.mkdtemp(prefix="sembr-check-"))
    temp_input = temp_dir / args.input.name
    temp_output = temp_dir / args.output.name
    shutil.copy2(args.input, temp_input)
    shutil.copy2(args.output, temp_output)

    input_text = temp_input.read_text(encoding="utf-8")
    output_text = temp_output.read_text(encoding="utf-8")

    file_type = detect_type(args.input, args.type)
    if file_type == "latex":
        normalized_input, input_map = normalize_with_map_latex(input_text)
        normalized_output, output_map = normalize_with_map_latex(output_text)
    else:
        normalized_input, input_map = normalize_with_map_text(input_text)
        normalized_output, output_map = normalize_with_map_text(output_text)

    if normalized_input == normalized_output:
        print("OK: content matches after normalizing line breaks.")
        if args.target and args.target != args.output:
            replace_file(args.target, output_text)
            print(f"Target replaced: {args.target}")
        if args.keep_temp:
            print(f"Temp dir preserved: {temp_dir}")
        else:
            shutil.rmtree(temp_dir, ignore_errors=True)
        return 0

    diffs = [
        op for op in difflib.SequenceMatcher(a=normalized_input, b=normalized_output).get_opcodes()
        if op[0] != "equal"
    ]
    print("Mismatch: content differs beyond line breaks.", file=sys.stderr)
    print(
        f"Input length: {len(normalized_input)}, Output length: {len(normalized_output)}",
        file=sys.stderr,
    )
    print(f"Total inconsistencies: {len(diffs)}", file=sys.stderr)
    for idx, (tag, a0, a1, b0, b1) in enumerate(diffs, 1):
        a_seg = normalized_input[a0:a1]
        b_seg = normalized_output[b0:b1]
        input_pos = index_to_line_col(a0, input_map)
        output_pos = index_to_line_col(b0, output_map)
        hint = hint_for_change(tag, a_seg, b_seg, file_type)
        print(
            f"[{idx}] {tag} input@{input_pos[0]}:{input_pos[1]} "
            f"output@{output_pos[0]}:{output_pos[1]}",
            file=sys.stderr,
        )
        print(f"  input : {snippet(normalized_input, a0, a1)!r}", file=sys.stderr)
        print(f"  output: {snippet(normalized_output, b0, b1)!r}", file=sys.stderr)
        print(f"  hint  : {hint}", file=sys.stderr)
    if args.target:
        print(f"Target not replaced: {args.target}", file=sys.stderr)

    if args.keep_temp:
        print(f"Temp dir preserved: {temp_dir}", file=sys.stderr)
    else:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
