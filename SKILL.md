---
name: sembr
description: >
  Apply Semantic Line Breaks (SemBr) to plain text or markup (LaTeX, Markdown, etc.)
  by only adding or removing line breaks while preserving words, markup,
  and rendered output.
  Use when reflowing text into semantic line breaks
  or enforcing a target line length range.
---

# SemBr Line Breaking

## Quick start
- Read `references/sembr-prompt.md`
  and follow it exactly.
- Treat the user-provided text as the only input;
  do not change any characters other than line breaks.
- Respect `min_length` and `max_length` parameters;
  default to 40 and 60 when not provided.

## Workflow
1. Ignore existing line breaks.
2. Identify sentences, clauses, and semantic units.
3. Insert line breaks after sentences first,
   then after clause boundaries,
   then optionally for length or clarity.
4. Preserve markup, links, and formatting;
   keep code blocks unchanged.
5. Save input and output to a temp dir
   to avoid token-heavy inline edits.
6. Replace the target file
   from the temp output
   using a replace tool
   (atomic move or apply_patch).
7. Output only the reformatted text,
   with no explanations.

## Quality checks
- Verify no text changes other than line breaks.
- Confirm rendered output remains identical.
- Ensure line breaks comply
  with SemBr rules and style preferences.
- Run the checker after SemBr:
  `scripts/check-consistency.py input output --target /path/to/target`
  (use `--type latex` when needed).
- If the checker reports inconsistencies,
  let it rewrap and replace the output file.

## Reference
- Full specification and examples:
  `references/sembr-prompt.md`
