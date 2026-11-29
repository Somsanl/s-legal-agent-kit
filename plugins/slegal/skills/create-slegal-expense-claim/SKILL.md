---
name: create-slegal-expense-claim
description: Create, update, and verify auditable S-Legal self-service Employee Expense Reimbursement Claims (`EC`) and case-linked expenses via Live S-Legal MCP (`slegal_case_search`, `slegal_intake_get`, `slegal_intake_create`, `slegal_upload_prepare`, `slegal_upload_finalize`, `slegal_expense_draft_create`, `slegal_expense_draft_update`, `slegal_case_expense_record`, `slegal_expense_search`, `slegal_draft_get`, `slegal_draft_cancel`). Designed to work cleanly with the lawyer 5-scope isolation (`context:read`, `legal:read`, `legal:write`, `expenses:draft`, `evidence:write`) with zero accounting access required, enforcing intake completeness, Work-Proof requirements for billable/travel expenses, duplicate protection, and tax review guardrails.
---

# Create S-Legal Expense Claim (Live MCP)

สร้าง ตรวจสอบ และติดตามคำขอเบิกคืนค่าใช้จ่ายสำรองจ่ายของตนเอง (`EC` หน้า `/accounting/employee-claims`) และค่าใช้จ่ายสำนวนผ่าน **Live S-Legal MCP** อย่างปลอดภัยและตรวจสอบย้อนกลับได้ครบทุกขั้นตอน

> **รองรับสิทธิ์ทนายความ 5 Scopes โดยไม่ต้องมีสิทธิ์บัญชี:** คีย์ที่มีขอบเขต `context:read`, `legal:read`, `legal:write`, `expenses:draft`, `evidence:write` สามารถค้นหาสำนวน อัปโหลดหลักฐานสลิป/ใบเสร็จ (`purpose: "expense_evidence"`), สร้าง/แก้ไขร่างตั้งเบิกของตนเอง, และบันทึกค่าใช้จ่ายสำนวนได้ครบวงจร โดยเซิร์ฟเวอร์จะตัดสิทธิ์เครื่องมือบัญชี (`accounting:*`) และข้อมูลทางการเงินออกโดยอัตโนมัติ

## Load the Relevant References

- อ่าน [`references/intake-contract.md`](references/intake-contract.md) ก่อนตอบคำขอตั้งเบิกทุกครั้ง เพื่อตรวจข้อมูลบังคับและเงื่อนไข Work-Proof
- อ่าน [`references/system-workflow.md`](references/system-workflow.md) ก่อนเรียก MCP อัปโหลดไฟล์และสร้าง/แก้ไขร่าง `EC`
- อ่าน [`references/tax-review.md`](references/tax-review.md) ทุกครั้งที่มีประเด็น `VAT`, `WHT`, ใบเสร็จ หรือใบกำกับภาษี

---

## Ordered Workflow

### 1. ตรวจสอบขอบเขตสิทธิ์และอำนาจการกระทำ (Scope & Authority)
- เรียก `slegal_whoami` หากยังไม่ทราบสิทธิ์ของคีย์ปัจจุบัน (ยืนยันตัวตนผู้ขอเบิกจากเจ้าของ API Key จริงเท่านั้น)
- คำขอเช่น `"สร้างรายการ"`, `"บันทึกค่าใช้จ่าย"`, หรือ `"ทำคำขอเบิก"` อนุญาตให้ **สร้างหรืออัปเดตร่าง (`draft`) พร้อมแนบหลักฐาน** เท่านั้น
- **Red Line (ห้ามทำเองผ่าน MCP):** ห้ามอนุมัติคำขอเบิก (`approve`), สร้างใบสำคัญจ่าย (`PV`), บันทึกจ่ายเงิน (`paid`), โพสต์สมุดรายวัน (`GL`), ยื่นภาษี (`VAT`/`WHT`), หรือจัดสรรบัญชีบริหารหุ้นส่วน (`Partner Ledger`) — การอนุมัติและจ่ายเงินต้องดำเนินการโดยผู้มีอำนาจผ่าน S-Legal Web UI เท่านั้น

### 2. ตรวจอ่านหลักฐานทุกใบและแยกกลุ่มรายการ (Inspect & Group)
- ตรวจอ่าน PDF ทุกหน้าและรูปภาพสลิป/ใบเสร็จ/ตั๋วเดินทาง/หลักฐานการทำงานทุกใบให้ชัดเจน (ห้ามเดาจากชื่อไฟล์)
- แยก 1 ร่างต่อ 1 รายการ/ธุรกรรมอิสระ ห้ามรวมใบเสร็จคนละร้าน คนละเลขที่ หรือคนละวันจ่ายที่ไม่เกี่ยวข้องกันเข้าด้วยกัน
- ตรวจหาคำขอซ้ำล่วงหน้าด้วย **`slegal_expense_search`** (เทียบเลขเอกสาร, วันจ่าย, ยอดเงิน, ชื่อร้าน) และตรวจแฟ้มรับหลักฐานที่ค้างอยู่ด้วย **`slegal_intake_get({})`**

### 3. ตรวจประตูข้อมูลบังคับ & กฎ Work-Proof (Mandatory Intake & Work-Proof Gate)
- สกัดเฉพาะข้อเท็จจริงที่มีหลักฐานรองรับจริง ห้ามแต่งวันที่ ยอดเงิน ผู้จ่ายจริง สำนวน หรือการตัดสินใจเรียกเก็บลูกค้าขึ้นเอง
- **กฎ Work-Proof บังคับ (ห้ามละเลย):**
  - ค่าใช้จ่ายที่ **เรียกเก็บลูกความ (`is_billable_to_client` / `rechargeDecision: "recharge"`)** หรือ **หมวดค่าเดินทาง (`expenseCategory: "travel"`)** ต้องมีหลักฐานยืนยันการปฏิบัติงานหรือการเดินทางเสร็จสิ้นแล้วแนบด้วย (`work_evidence` เช่น ใบนัด/รายงานศาล, ภาพหรือบันทึกการประชุม, Boarding Pass — ไม่ใช่เพียงใบจองล่วงหน้า)
- หากข้อมูลสำคัญยังขาดหรือขัดแย้งกัน (ตรวจตาม [`references/intake-contract.md`](references/intake-contract.md)) ให้ถามรวมในครั้งเดียวเฉพาะจุดที่ขาดก่อนสร้างร่าง

### 4. กระทบยอดเงินและแปลงวันที่ (Reconcile Money & Dates)
- ตรวจความถูกต้องระดับสตางค์: `ยอดรวม (gross) = ยอดก่อน VAT + VAT` และ `ยอดเบิกคืนสุทธิ = ยอดรวม - WHT`
- แปลงวันที่ พ.ศ. เป็น ISO `YYYY-MM-DD` ตามวันในหลักฐานจริง โดยแยกวันที่เอกสาร วันที่จ่ายจริง และวันที่ตั้งเบิกออกจากกัน
- กระทบยอดใบเสร็จ/ใบกำกับภาษีกับสลิปโอนเงินจริง หากต่างกันให้ระบุเหตุผลชัดเจน (เช่น ค่าธรรมเนียม ส่วนลด หรืออัตราแลกเปลี่ยน)

### 5. อัปโหลดหลักฐานและสร้างร่างอย่างปลอดภัย (Upload & Create Draft via MCP)
1. **ผูกสำนวน (ถ้าเกี่ยวข้องกับคดี):** เรียก `slegal_case_search` เพื่อดึง `caseId` ด้วย `เลขคดีดำ` หรือชื่อเรื่อง (ห้ามใช้รหัสภายใน `SL-...` เป็นเลขอ้างอิงหลักกับผู้ใช้)
2. **เปิด/ตรวจแฟ้มรับหลักฐาน:**
   - เรียก `slegal_intake_get({})` ก่อนเสมอ หากมีแฟ้มเดิมค้างอยู่ (`fileCount > 0`) ให้รายงานผู้ใช้ก่อนว่าจะใช้ต่อหรือยกเลิกด้วย `slegal_intake_cancel`
   - เรียก `slegal_intake_create({ idempotencyKey })` เพื่อเปิดแฟ้มใหม่
3. **อัปโหลดไฟล์ทุกใบ (`.pdf`, `.jpg`, `.png`, `.webp`):**
   - คำนวณ `sizeBytes` และ `sha256` ของไฟล์จริง -> เรียก **`slegal_upload_prepare`** (สำหรับการตั้งเบิกทนายความ ใช้ `purpose: "expense_evidence"` หรือค่าตั้งต้นสำหรับหลักฐานเบิกจ่าย — **ห้ามส่ง `purpose: "bank_statement"`**) -> อัปโหลดไบต์ไฟล์ด้วย `PUT` ไปยัง `upload.uploadPath` (ใช้คีย์จาก `~/.slegal/mcp/api_key` โดยห้ามพิมพ์หรือบันทึกลงไฟล์/แชต) -> เรียก **`slegal_upload_finalize`**
4. **สร้างร่างตั้งเบิก:**
   - ใช้ **`slegal_expense_draft_create`** (หรือ **`slegal_case_expense_record`** เมื่อผูกสำนวนพร้อมระบุ `rechargeDecision`: `'recharge' | 'included' | 'non_billable'`) โดยอ้างอิง `intakeId` และ `evidenceUploadIds` ครบทุกไฟล์
   - หากเกิด Timeout ห้ามสร้างซ้ำด้วย `idempotencyKey` ใหม่ทันที — ให้ตรวจผลก่อนด้วย `slegal_command_status` และ `slegal_expense_search`
   - หากต้องแก้หรือยกเลิกร่างเดิมที่ยังไม่ส่งอนุมัติ ใช้ `slegal_draft_get({ kind: "expense", recordId })` เพื่อดึง `updatedAt` แล้วเรียก `slegal_expense_draft_update` หรือ `slegal_draft_cancel`

### 6. ตรวจสอบย้อนกลับและสรุปผล (Verify & Report)
- อ่านทวนรายการที่บันทึกแล้วด้วย `slegal_draft_get` / `slegal_expense_search`
- สรุปผลให้ชัดเจน: เลขที่คำขอ (`EC...`), `เลขคดีดำ` (ถ้ามี), ผู้ขอเบิก, ร้านค้า/ผู้รับเงิน, ยอดก่อน VAT / VAT / WHT / ยอดเบิกคืนสุทธิ, จำนวนไฟล์ที่แนบ, สถานะหลักฐาน/Work-Proof, เอกสารที่ยังขาด (ถ้ามี), และขั้นตอนถัดไปบนหน้าเว็บ `/accounting/employee-claims`

---

## Safety Rules

- คงไฟล์ต้นฉบับไว้เสมอ ห้ามลบหรือเขียนทับเอกสารหลักฐานจริง
- หยุดทันทีหากพบงวดบัญชีปิด, สิทธิ์ไม่ผ่าน, ข้อมูลซ้ำ, ยอดเงินอ่านไม่ออก/ไม่สมดุล, หรือเอกสารขัดแย้งกันเอง
- ห้ามพิมพ์คีย์ลับ `slk_...`, Cookie, Token, หรือเลขบัญชีเต็มในแชตหรือไฟล์งาน
- หากขาดใบเสร็จต้นฉบับและผู้ใช้ยืนยันให้สร้างร่างเพื่อติดตามต่อ ให้คงสถานะ `draft` / `needs_more_evidence`, ไม่ขอใช้สิทธิ VAT, และระบุรายการเอกสารที่ขาดชัดเจน
