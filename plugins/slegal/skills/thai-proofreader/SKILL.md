---
name: thai-proofreader
description: Thai proofreading workflow for correcting misspelled Thai words, plausible but wrong spellings, missing words, meaningless phrases, duplicated words, wrong particles, and formal Thai wording. Use when asked to proofread Thai text, พิสูจน์อักษร, ตรวจคำผิด, ตรวจคำตก, ตรวจภาษาไทย, polish Thai drafting, or review Thai spelling beyond ordinary spellcheck in plain text, Markdown, DOCX-extracted text, legal drafts, letters, reports, or business documents.
---

# Thai Proofreader

## Core Approach

Use one proofreading workflow:

1. Deterministic scan: run `scripts/thai_proofread_scan.py` (bundled in this skill directory) once for the current text revision when readable text can be passed to it. Reuse results already obtained for this revision. Treat the output as a first filter, not the final answer.
2. Combined meaning and correction pass: read sentence by sentence for missing or duplicated words, meaningless phrases, wrong particles, subject-verb-object breaks, and plausible but wrong wording. Fix clear mistakes while preserving meaning, tone, legal effect, names, numbers, citations, document IDs, and deliberate terminology. Apply the automatic style rules below within this same pass when the text is eligible.

Do not rewrite style aggressively unless the user asks. Separate "wrong" from "can be improved".

## Automatic Thai language review

Use [references/thai-humanizer.md](references/thai-humanizer.md) automatically for new AI-written Thai prose or a user-authorized prose/style revision. Read it once and integrate its condensed Humanizer rules into the combined pass above; do not start a separate multi-pass Humanizer workflow. If the parent drafting skill already reviewed the same draft, preserve that result and check only correctness issues and changed passages. Mark the reviewed draft in working context before handing it to DOCX production (`thai-legal-drafting`).

For requests limited to spelling/proofreading, template filling, or formatting, preserve the original prose style and structure. Report optional improvements as `ปรับสำนวน`; do not silently rewrite them. Protected template text, quotations, and source clauses remain unchanged except for a correction explicitly within the user's requested scope.

## Workflow

For a readable local text or Markdown file, run the bundled scanner from the skill directory:

```bash
python3 scripts/thai_proofread_scan.py <path>
```

For pasted text, the script can read stdin:

```bash
printf '%s\n' '<thai text>' | python3 scripts/thai_proofread_scan.py -
```

Then complete the combined meaning and correction pass. Ordinary spellcheck often misses Thai errors because the wrong token is still a plausible word, for example `สถานะการณ์` instead of `สถานการณ์`, `โจทย์` instead of `โจทก์` in a litigation context, or `หนี` instead of `หนี้` in a debt context.

Load `references/common-errors.tsv` when adding new patterns or when the deterministic scan flags a term that needs explanation. Keep new entries exact and conservative; ambiguous terms belong in the manual review, not necessarily in the scanner.

## What To Catch

- Clear misspellings: `อนุญาติ` -> `อนุญาต`, `คำนวน` -> `คำนวณ`, `สังเกตุ` -> `สังเกต`.
- Valid-looking wrong words: `สถานะการณ์` -> `สถานการณ์`, `ชำระหนี` -> `ชำระหนี้`.
- Context-sensitive legal/business terms: check `โจทก์/โจทย์`, `สิทธิ/สิทธิ์`, `บุริมสิทธิ/บุริมสิทธิ์`, `กฎ/กฏ`, `ปรากฏ/ปรากฎ`, `หนี้/หนี`.
- Missing or meaningless wording: missing subject, missing object, missing verb, orphaned modifiers, double connectors, duplicated particles, and sentence endings that do not complete the thought.
- Register and particles: `นะค่ะ` should usually be `นะคะ`; formal documents usually need `ครับ/ค่ะ` removed unless they are quoted speech.

## Output Style

If the user asks to "ตรวจ" or "พิสูจน์อักษร", return a concise correction table:

| ตำแหน่ง | เดิม | แก้เป็น | เหตุผล | ระดับ |
|---|---|---|---|---|

Use levels:

- `ผิดแน่`: typo or spelling error with high confidence.
- `ควรแก้`: likely wrong in context, but confirm if it is a name, quoted text, or intentional wording.
- `ปรับสำนวน`: not wrong, but clearer or more formal.

If the user asks to "แก้ให้เลย", provide the corrected text first, then a short change log. For pleadings, contracts, and legal reports, preserve numbering, paragraph structure, citations, exhibit labels (`หมาย จ.`, `หมาย ล.`), and defined terms.

## Resource Notes

`scripts/thai_proofread_scan.py` detects exact known errors from `references/common-errors.tsv` and adjacent duplicated Thai words. It cannot detect every missing word or context error; always perform the meaning pass after running it.
