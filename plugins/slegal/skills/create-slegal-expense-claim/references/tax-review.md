# Tax and Evidence Review Guardrails

Use S-Legal's current rules and the source documents. Keep uncertain tax treatment pending for accounting/auditor review.

## Input VAT

Before recommending input VAT claimability, verify all of the following:

- The document is a **full tax invoice** (ใบกำกับภาษีแบบเต็มรูปตาม ม.86/4), not merely a payment slip, quotation, booking confirmation, or abbreviated receipt.
- Seller legal name, address, tax ID, and branch are legible.
- Buyer name and address identify the office company correctly.
- Tax-invoice number and date are legible.
- Goods/services, amount before VAT, VAT, and total reconcile.
- The vendor is registered with a valid tax ID in S-Legal.
- The file is stored as a full tax invoice (`tax_invoice`) rather than generic work evidence.

If any item is missing, keep input VAT not claimable or pending review. Do not fabricate a VAT split from a VAT-inclusive amount unless the document legally and mathematically supports it.

Reference: Revenue Department guidance on full tax invoices under Section 86/4 (https://www.rd.go.th/).

## Withholding Tax (`WHT`)

- Determine the recipient type (individual `ภ.ง.ด.3` vs juristic `ภ.ง.ด.53`), nature of payment, taxable base, whether tax was actually withheld, and who performed the withholding.
- Never infer the WHT rate or filing form solely from a generic label such as `"service fee"`.
- Distinguish `withheld_by_claimant`, `paid_gross_no_withholding`, and `not_applicable` according to what actually happened.
- When payment may be subject to WHT but facts are incomplete, record a pending review note and do not submit for approval.
- Reconcile the WHT amount to the net amount actually paid.

## Evidence Hierarchy

- **Primary accounting evidence:** receipt, receipt/tax invoice, or full tax invoice.
- **Payment evidence:** bank/card slip or statement transaction proving who paid and how much.
- **Work / Supporting evidence (`work_evidence`):** court schedule/report, meeting log, boarding pass, work record, correspondence, or approval (**mandatory when `is_billable_to_client` or `travel`**).

Payment evidence proves payment but does not replace the primary receipt/tax invoice. An itinerary or ticket booking proves planned travel, not completed service or travel.

## Exceptions and Follow-up

If the primary document or Work-Proof is missing:

- Keep the claim in `draft` or `needs_more_evidence`.
- State exactly what document is missing and who must obtain it.
- Do not claim VAT while the full tax invoice is missing.
- Do not describe the document set as complete.
- Any formal document exception override (`waive` / `follow_up`) must be performed by an authorized admin/accountant on the Web UI with audit trail.
