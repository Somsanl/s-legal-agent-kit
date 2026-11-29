---
name: thai-contract-review
description: Analyze Thai or Thailand-governed contracts only when the user explicitly asks to analyze, review, check, revise, or comment on a contract, MOU, term sheet, lease, service agreement, loan or security document, employment agreement, settlement agreement, procurement document, or specific contract clause. Do not use for litigation case analysis, dispute strategy, pleadings, evidence review, legal opinions about case merits, or general legal research unless the requested task is specifically contract analysis; use Thai OCR tools when the contract source is scanned or image-based.
---

# Thai Contract Review

## Core Rule

Review from the user's position, not from a neutral drafting perspective. Do not give a full final analysis until the contract text, the user's side, and the user's concerns are reasonably clear.

Start with a short issue summary, then gather missing context, then research official legal sources, then analyze. Never invent laws, case law, regulator interpretations, counterparty facts, or registration status.

## Automatic Thai language review

Apply the shared Thai Humanizer rules in `thai-proofreader` (`references/thai-humanizer.md`) automatically to AI-written summaries, analysis, reasons, and proposed wording within the authorized revision scope. Read the reference once, then perform one combined meaning/style review after analysis and before saving or formatting. This skill owns the review when analyzing the contract or changing clause substance. When the request is only proofreading or prose cleanup of completed analysis, `thai-proofreader` owns the single language pass; return the requested passage without reopening intake, research, or a full contract-review report. Record the current draft as reviewed in working context so later steps skip another style pass. Use this skill's required format for a full analysis, without draft/critique noise.

Keep quoted/source contract text exact, and preserve obligations, rights, exceptions, deadlines, risk ratings, citations, clause numbers, defined terms, required headings, and risk-table columns. Automatic prose cleanup does not authorize rewriting the contract itself or broaden the user's requested clause changes.

## Trigger Boundary

Use this skill only for contract analysis or clause review. The user must be asking to analyze, review, check, revise, comment on, or negotiate a contract or specific contract wording.

Do not use this skill for:

- litigation or case analysis
- dispute strategy
- pleadings, petitions, statements, or court submissions
- evidence review or witness/fact chronology
- legal opinions about case merits
- bankruptcy, enforcement, criminal, civil, administrative, or regulatory case analysis unless the immediate task is to review a contract clause
- general legal research that is not tied to a contract review

If the task involves both a dispute and a contract, use this skill only for the contract-language part. Handle the case-analysis part with a separate legal workflow (`thai-junior-lawyer-playbook` / `slegal-case-intake`) or ask the user whether they want contract review or case analysis.

## Workflow

1. Read the contract or source named by the user.
   - If the file is text-readable, extract/read it directly.
   - If the file is scanned, image-based, low quality, or mixed PDF images, use your installed Thai OCR tool before analyzing.
   - Preserve page numbers, clause numbers, exhibit names, and dates whenever possible.
2. Give an initial summary before analysis:
   - contract type and commercial purpose
   - parties and role labels found in the document
   - governing law, dispute forum, term, payment, termination, liability, security, IP/confidentiality, and unusual clauses
   - missing information that may affect the review
3. If the user has not said which party they are, ask:
   - `คุณเป็นฝ่ายใดในสัญญานี้ และต้องการให้มองผลประโยชน์ของฝ่ายใดเป็นหลักครับ`
4. Ask for concerns before final analysis:
   - `มีข้อกังวลเฉพาะเรื่องใดไหมครับ เช่น การชำระเงิน การบอกเลิก ความรับผิด ค่าปรับ ทรัพย์สินทางปัญญา ข้อมูลลับ การผิดนัด การค้ำประกัน หรือการบังคับใช้`
   - Use the answer as extra context, but still identify other issues a careful lawyer should flag.
5. Research law and interpretation using the official-source hierarchy.
   - Read [`references/legal-source-hierarchy.md`](references/legal-source-hierarchy.md) when legal research is needed.
   - Verify current official sources for any issue where the law, regulation, policy, form, fee, or official interpretation may have changed.
6. Analyze only after enough context exists. If a material fact is missing, state the assumption and the effect of that uncertainty.
7. Save useful outputs when the user asks for a file or when a case/project folder is provided:
   - Save extracted OCR text, legal analysis, and draft/revised clauses cleanly in `<โฟลเดอร์งาน/คดี>` (or upload/attach to S-Legal case documents via `slegal_case_document_upload` when part of a case).
   - If no workspace folder is provided, return the analysis in chat and state what should be saved.
8. If the saved output is a Thai `.docx` report or revised contract, follow the general office document standard in **`thai-legal-drafting`** (`15 pt` `TH SarabunPSK` or `TH Sarabun New`, `<w:cs/>`, `w:lang="th-TH"`, `<w:noProof/>`, and NO accidental `thaiDistribute`, strict `docGrid`, `characterSpacingControl w:val="doNotCompress"`, or converter-created `applyBreakingRules` in ordinary contract/report body text). Export/render to PDF and visually inspect before delivery.

## Research Standard

Use this priority order:

1. Royal Gazette first for laws, royal decrees, ministerial regulations, notifications, orders, and official promulgated text.
2. If the Royal Gazette source is unavailable or impractical for the exact issue, use official government or regulator websites, especially the Office of the Council of State legal database and the responsible agency.
3. For interpretation, prefer Supreme Court decisions, official regulator rulings/guidelines/FAQs, official circulars, and agency interpretations. Clearly label whether the source is binding law, administrative guidance, court interpretation, or non-binding reference.
4. Use secondary sources only as leads. Do not rely on them as the main authority unless official sources cannot be found, and label them as secondary.

For every legal rule relied on, capture: title/source, issuing authority, publication or effective date, relevant section/clause, URL or file path, and how it affects the contract.

## Output

Use [`references/output-template.md`](references/output-template.md) for the full report structure when preparing a formal review. For a full contract review, the default answer must include the sections below. A request limited to a clause or to prose correction follows that narrower scope and does not require creating a full report.

1. `สรุปประเด็นสำคัญ`
2. `ข้อกฎหมายและแหล่งอ้างอิง`
3. `ตารางความเสี่ยง`
4. `ข้อความที่ควรแก้และเหตุผล`
5. `ความน่าเชื่อถือของคู่สัญญา`
6. `คำถามหรือเอกสารที่ต้องขอเพิ่ม`

Risk table columns:

```text
ข้อ/หน้า | ประเด็นเสี่ยง | กระทบฝ่ายใด | เหตุผล | ระดับความร้ายแรง | โอกาสเกิด | แก้/รับได้ | ข้อเสนอ
```

Severity scale:

- `Critical`: เสี่ยงเสียสิทธิหลัก ความรับผิดไม่จำกัด ความเสี่ยงกำกับดูแล/อาญา การบังคับใช้ไม่ได้ หรือความเสียหายสูงและย้อนคืนยาก
- `High`: กระทบเงินจำนวนมาก สิทธิเลิกสัญญา ความรับผิด ทรัพย์สินทางปัญญา ความลับ หลักประกัน หรือการผิดนัดอย่างมีนัยสำคัญ
- `Medium`: จัดการได้แต่ควรแก้ให้ชัด ลดข้อพิพาท หรือเพิ่มเงื่อนไขคุ้มครอง
- `Low`: ประเด็นถ้อยคำ ความชัดเจน กระบวนการ เอกสารแนบ หรือความครบถ้วน

## Counterparty Credibility

Assess credibility only from available evidence. Prefer official public records first, such as company registration data (e.g., DBD via `slegal-dbd-order` when authorized), regulator records, public sanctions, public litigation or judgment records, and official announcements. If live research is not performed, mark this section as `ยังไม่ได้ตรวจสอบจากแหล่งข้อมูลภายนอก`.

Do not state that a counterparty is reliable, insolvent, sanctioned, fraudulent, or involved in litigation unless supported by a cited source. Separate facts, red flags, and practical due-diligence recommendations.

## Privacy

Contracts and identity documents are sensitive. Do not upload or disclose full contract text to external services unless the user has authorized that workflow or the active legal-workspace policy already permits it. When quoting the contract in chat, quote only the clauses needed for analysis.

## References

- [`references/intake-checklist.md`](references/intake-checklist.md): questions to ask before analysis.
- [`references/legal-source-hierarchy.md`](references/legal-source-hierarchy.md): official Thai legal sources and citation rules.
- [`references/output-template.md`](references/output-template.md): formal Thai contract review template.
