# Mandatory Expense-Reimbursement Intake Contract

Use this contract as a hard gate before creating a draft via MCP. Extract supported facts first, then ask only for missing or conflicting facts.

## Minimum Required Before Creating a Draft

1. **Claimant / reimbursement recipient**
   - Authenticated API-key owner (`slegal_whoami`) or exact claimant when authorized.
   - Note: With the lawyer 5-scope key, claims are restricted strictly to the owner's own reimbursement claims.
2. **Actual payer and money source**
   - Who paid the vendor (personally advanced vs company-paid).
   - Payment method and reference to reconcile proof; mask account numbers except the last four digits.
3. **Transaction date**
   - Actual expense/payment date (`expenseDate`) from the receipt/slip, plus `claimDate` when different.
4. **Business purpose**
   - Clear printable business reason (`purpose`) and line description (`description`).
   - Related case (`blackCaseNo` / `caseId` via `slegal_case_search`), client, or general office expense.
5. **Vendor / payee**
   - Vendor name; vendor tax ID and address when VAT or WHT may apply.
6. **Expense category**
   - Choose an accurate category: `travel`, `court_fee`, `documents`, `delivery`, `accommodation`, `reception`, or `other`.
7. **Money breakdown**
   - Amount before VAT, VAT, gross total, WHT rate/amount/treatment, and net reimbursement.
   - Never fabricate a VAT split from a gross-only receipt unless the document legally and mathematically supports it.
8. **Billing decision (`rechargeDecision`) & Work-Proof**
   - Billable to a client (`recharge`), included in fee (`included`), or office expense (`non_billable`).
   - **Mandatory Work-Proof Gate**: If `is_billable_to_client` (`recharge`) OR `expenseCategory == "travel"`, require work/travel completion proof (`work_evidence`), not merely a booking itinerary.
9. **At least one readable evidence file**
   - PDF, JPEG, PNG, or WebP (or `.HEIC` converted/handled via web Drop & Go if needed).
10. **Stable idempotency reference**
    - Unique `idempotencyKey` derived from document/payment reference or file SHA-256 (reused on retry).

Do not silently fabricate missing facts or alter receipt dates.

## Documents Required Before Evidence Can Be Treated as Complete

- Primary receipt or full tax invoice (`receipt` / `tax_invoice`).
- Payment proof (`payment_proof`) for personal reimbursement.
- Supporting `work_evidence` when billable to a client or travel-related.
- Complete VAT/WHT data when applicable.

Payment proof alone does not replace a receipt or tax invoice. A ticket, itinerary, meeting photo, or chat screenshot alone is supporting evidence (`work_evidence`), not the primary accounting document.

## Scenario-Specific Requirements

### Travel or airfare (`travel`)
- Receipt/invoice, payment proof, ticket/itinerary, AND completion `work_evidence` (boarding pass, meeting/court proof).
- Traveler, route, travel dates, business purpose, and linked case/client.

### Court fees / service fees / official copies (`court_fee` / `documents`)
- Official court/agency receipt, case reference (`blackCaseNo` / `caseId`), and billing decision (`recharge` vs `included` vs `non_billable`).

### Fuel, tolls, parking, or local transport (`travel`)
- Receipt and payment proof where available, traveler/driver, route/destination, date, and business purpose (`work_evidence` when billable).
- If no receipt exists, require an exception reason and follow-up owner/due date; never mark evidence as complete.

### Vendor or professional service
- Invoice/receipt or full tax invoice, payment proof, service description, vendor legal name and tax ID, and explicit WHT treatment.

### Foreign-currency expense
- Original amount and currency, vendor document, card/bank settlement proof in THB, and exchange-rate source.

## Standard Missing-Information Message

Use this structure and omit items already known:

> เพื่อสร้างร่างคำขอเบิกใน S-Legal ให้ถูกต้อง กรุณาส่งหรือยืนยันข้อมูลที่ยังขาดดังนี้: (1) สำนวนคดี/ลูกความ หรือระบุเป็นค่าใช้จ่ายสำนักงาน (2) หมวดค่าใช้จ่ายและการตัดสินใจเรียกเก็บลูกความ (3) ยอดก่อน VAT, VAT, WHT และยอดเบิกคืนสุทธิ (4) ใบเสร็จหรือใบกำกับภาษี (5) สลิป/หลักฐานการจ่ายเงิน (6) หลักฐานการปฏิบัติงาน/เดินทาง (Work-Proof สำหรับค่าเดินทางหรือรายการเรียกเก็บลูกความ)

State which supplied files were recognized and why each missing item blocks completion.
