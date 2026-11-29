# S-Legal Live MCP Reimbursement Workflow

This reference describes the Live S-Legal MCP workflow for self-service Employee Expense Claims (`EC`) and case-linked expenses.

## Primary Web & MCP Locations

- **Web UI (Employee Claims)**: `/accounting/employee-claims` and `/accounting/employee-claims/{claimId}`
- **Mobile Drop & Go Upload**: `/expenses/u/{token}`
- **Live MCP Tools**:
  - Identity & Case Lookup: `slegal_whoami`, `slegal_case_search`, `slegal_command_status`
  - Intake & Evidence Upload: `slegal_intake_get`, `slegal_intake_create`, `slegal_intake_cancel`, `slegal_upload_prepare`, `slegal_upload_finalize`
  - Expense Draft & Case Expense: `slegal_expense_draft_create`, `slegal_expense_draft_update`, `slegal_case_expense_record`, `slegal_expense_search`, `slegal_draft_get`, `slegal_draft_cancel`

## Lawyer 5-Scope Isolation vs Accounting Scopes

- **Lawyer 5-Scope Key (`context:read`, `legal:read`, `legal:write`, `expenses:draft`, `evidence:write`)**:
  - Can inspect cases (`legal:read`), manage legal work (`legal:write`), upload expense/case evidence (`evidence:write`), and draft/update/search **their own** expense claims (`expenses:draft`).
  - Has **0 accounting tools** (`accounting:*` stripped server-side), cannot access `bank_statement` upload purpose, cannot view quotation amounts (`unlinkedQuotations` hidden), and cannot view other staff claims.
- **Accountant / Draft Key (`accounting:read`, `accounting:draft`)**:
  - Uses `slegal-accounting-ops` and `slegal-billing-ops` for company-wide `AP`, `PV`, `WHT`, `RC`, bank reconciliation staging, and client billing drafts (`EXP -> Draft INV`).

## Step-by-Step MCP Execution Contract

1. **Check Existing Intake**:
   - Call `slegal_intake_get({})`. If an active intake has pending uploaded files (`fileCount > 0`), inspect and ask the user before reusing or calling `slegal_intake_cancel` (with `expectedUpdatedAt` + `reason`).
2. **Create Fresh Intake**:
   - Call `slegal_intake_create({ idempotencyKey })` -> receive `recordId` (`intakeId`).
3. **Upload Every File Safely**:
   - Compute real file `sizeBytes` and lowercase 64-char hex `sha256`.
   - Call `slegal_upload_prepare({ idempotencyKey, intakeId, fileName, mimeType, sizeBytes, sha256 })` (allowed types: PDF, JPEG, PNG, WebP; within per-file size limits — do NOT pass `purpose: "bank_statement"` for expense claims).
   - Send raw file bytes via HTTP `PUT` to `upload.uploadPath` on the configured S-Legal host (`~/.slegal/mcp/endpoint`) with matching `Content-Type` and `Authorization: Bearer <key read from ~/.slegal/mcp/api_key>` (never echo the key to stdout, logs, or chat).
   - Call `slegal_upload_finalize({ idempotencyKey, uploadId })`.
4. **Create Draft Claim (`slegal_expense_draft_create`) or Case Expense (`slegal_case_expense_record`)**:
   - Reference `intakeId` and include **every** finalized `uploadId` in `items[].evidenceUploadIds`.
   - Supply real evidence-backed `expenseDate` (`YYYY-MM-DD`), `expenseCategory`, `vendorName`, `purpose`, `description`, `amountBeforeVat` (2-decimal string), `vatAmount`, and when linked to a case, `caseId` + `rechargeDecision` (`"recharge" | "included" | "non_billable"`).
   - For `recharge` or `travel`, ensure `work_evidence` is attached or clearly flag the missing Work-Proof blocker.
5. **Update / Cancel Unsubmitted Drafts Safely**:
   - Always call `slegal_draft_get({ kind: "expense", recordId })` first to obtain the exact microsecond `updatedAt` timestamp.
   - Pass `expectedUpdatedAt` into `slegal_expense_draft_update` or `slegal_draft_cancel`.
6. **Timeout Recovery**:
   - On any timeout, do NOT generate a new `idempotencyKey` and retry blindly. Call `slegal_command_status({ commandId })` or `slegal_expense_search` first.

## Safe Defaults & State Gates

Normal lifecycle:
1. `draft` (AI/MCP stops here)
2. `submitted` (or `needs_more_evidence`)
3. `approved` (authorized human reviewer only; Work-Proof & tax gates must pass)
4. Payment voucher (`PV`) & bank reconciliation (accounting Web UI only)
5. `paid` / posted to GL

- MCP drafts never self-approve, pay, post GL, claim unverified input VAT, or write to the Partner Management Ledger (`OMEC` / `Partner Ledger` are strictly separate memorandum books and READ ONLY via MCP).
