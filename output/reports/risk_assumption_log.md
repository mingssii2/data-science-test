# Risk & Assumption Log

**Date:** 2026-02-11
**Project:** Retail Promotion Effectiveness Analysis

## 🔴 Critical Risks (High Impact)

1. **Unobserved Causal Data (Missing Promo History)**
   - **Risk:** ข้อมูล `dh_causal_lookup` มี coverage เพียง ~5% ของ transactions ทั้งหมด
   - **Mitigation:** Assumption ว่า Transaction ที่ไม่มีข้อมูลใน causal lookup คือ **"No Promo"** (Not on Feature / Not on Display)
   - **Impact if False:** หากข้อมูลที่หายไปคือ "มีโปรโมชั่นแต่ไม่ได้บันทึก" จะทำให้ Baseline Sales สูงเกินจริง และ Incremental Sales ต่ำกว่าความเป็นจริง (Underestimation of Promo Effect)

2. **Net Sales vs Gross Sales (Returns Handling)**
   - **Risk:** `dollar_sales` มีค่าติดลบ (Returns) ซึ่งอาจทำให้ข้อมูลระดับ Transaction ดูเหมือนผิดปกติ และทำให้ `units` ติดลบได้
   - **Mitigation:** **(Updated per User Feedback)** ตัดสินใจ **เก็บข้อมูล Returns ไว้ทั้งหมด** เพื่อให้การ Aggregate รายสัปดาห์สะท้อน **"Net Sales"** ที่ถูกต้อง
   - **Impact:** ยอดขายรวมจะไม่เฟ้อเกินจริง แต่ต้องระวังในการคำนวณ Logarithm ใน Step 1 (Model จะต้อง Handle ค่าติดลบ/ศูนย์ ให้ดี — ปัจจุบัน Step 1 มี logic clip(lower=0) แล้ว)

## 🟡 Moderate Risks (Medium Impact)

3. **Gross Margin Estimate**
   - **Risk:** ไม่มีข้อมูลต้นทุน (Cost) จริง
   - **Mitigation:** ใช้ Assumption **Fixed Gross Margin = 30%** สำหรับทุกสินค้า
   - **Impact:** กำไรของสินค้าบางกลุ่ม (เช่น Commodity) อาจต่ำกว่า 30% ทำให้ ROI สูงเกินจริง หรือสินค้า Premium อาจสูงกว่า 30%

4. **Week to Calendar Mapping**
   - **Risk:** `week` 1-104 ไม่มีวันที่ระบุชัดเจน
   - **Mitigation:** ใช้ `week` เป็น time index แทนวันที่จริง
   - **Impact:** ไม่สามารถ map กับเทศกาล (Seasonality) จริงได้แม่นยำ (เช่น ปีใหม่, สงกรานต์)

## 🟢 Low Risks / Assumptions

5. **Geography Definition**
   - **Assumption:** `geography` 1 และ 2 เป็นภูมิภาคที่แตกต่างกันชัดเจน
   - **Validation:** ตรวจสอบด้วย Zip Code แล้วพบว่าแยกกลุ่มกันค่อนข้างชัดเจน

6. **Unit Normalization**
   - **Assumption:** `FL OZ` มีค่าเท่ากับ `OZ` (Fluid Ounce vs Weight Ounce)
   - **Validation:** ในบริบทสินค้าอุปโภคบริโภคทั่วไป ยอมรับได้สำหรับการเปรียบเทียบขนาด
