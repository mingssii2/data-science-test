# Retail Promotion Effectiveness Analysis: Data Preparation & Cleaning

## Executive Summary
เอกสารฉบับนี้รวบรวมรายละเอียดทางเทคนิคสำหรับกระบวนการเตรียมข้อมูล (Data Preparation) ซึ่งเป็นขั้นตอนแรกและสำคัญที่สุดในการวิเคราะห์ประสิทธิภาพโปรโมชั่น (Promotion Effectiveness) ระบบได้ทำการรวบรวมข้อมูลจาก 4 แหล่งหลัก (Transactions, Products, Causal, Stores) ทำความสะอาดข้อมูลที่มีความผิดปกติ โดยเฉพาะฟิลด์ขนาดสินค้า (`product_size`) และสร้างชุดข้อมูลมาตรฐาน (Analysis-Ready Dataset) เพื่อนำไปคำนวณ Incremental Sales และ ROI ในลำดับถัดไป

---

## Problem Statement
จากการสำรวจข้อมูลดิบ พบปัญหาเชิงโครงสร้างที่อาจส่งผลกระทบต่อความแม่นยำของการวิเคราะห์:
1.  **Inconsistent Product Sizes:** ข้อมูลขนาดสินค้าในตาราง `product_lookup` ไม่เป็นมาตรฐานเดียวกัน (เช่น มีหน่วยผสม LB/OZ, การใช้รหัสย่อ KH#, หรือค่าว่าง) ทำให้ไม่สามารถคำนวณ Price per Unit ได้
2.  **Data Integrity Issues:** มีรายการขาย (Transactions) บางส่วนที่อ้างอิงรหัสสินค้า (UPC) ที่ไม่มีอยู่ในฐานข้อมูลสินค้าหลัก
3.  **Missing Financial Metrics:** ข้อมูลดิบไม่มีต้นทุนสินค้า (Cost) ทำให้ไม่สามารถคำนวณกำไรขั้นต้น (Gross Profit) ได้โดยตรง

---

## Methodology & Logical Reasoning

### 1. Data Cleaning Strategy: Product Size Standardization
**Logic:** การเปรียบเทียบราคาและผลกำไรจำเป็นต้องมีหน่วยวัดที่เป็นมาตรฐานเดียวกัน (Normalized Unit) เราจึงเลือก **"Ounces (OZ)"** เป็นหน่วยกลาง

*   **Regex-Based Extraction:** สำหรับสินค้าที่ระบุขนาดเป็นรหัสที่ไม่สื่อความหมาย (เช่น `KH#`, `##########`, `NO TAG`) ระบบใช้อัลกอริทึม Regular Expression ดึงข้อมูลขนาดที่ซ่อนอยู่ในคำอธิบายสินค้า (`product_description`) แทน
    *   *Example:* `DECECCO CAPELLINI 16OZ` -> Extracted `16 OZ`
*   **Unit Conversion:** แปลงหน่วยวัดต่างๆ ให้เป็น OZ ทั้งหมด
    *   `LB` -> คูณ 16
    *   `GAL` -> คูณ 128
    *   `FL OZ` -> ปัดเป็น `OZ`
*   **Handling Compound Units:** กรณีหน่วยผสม (เช่น `6 LB 11 OZ`) ระบบจะคำนวณรวมเป็นค่าเดียว (`107 OZ`)

### 2. Data Integration & Enrichment
**Logic:** สร้างตารางข้อมูลกลางที่รวมทุก Dimension (Product, Store, Promo, Time) ไว้ด้วยกันเพื่อให้ง่ายต่อการวิเคราะห์แบบ Cross-dimensional

*   **Merging Strategy:** ใช้ `LEFT JOIN` โดยยึด Transaction เป็นหลัก เชื่อมกับ Product (ด้วย UPC), Causal (ด้วย UPC+Store+Week), และ Store (ด้วย Store ID)
*   **Derived Metrics:**
    *   **Unit Price:** คำนวณจาก `dollar_sales / units` เพื่อใช้ตรวจสอบความผิดปกติของราคา
    *   **Gross Profit Estimation:** เนื่องจากไม่มีข้อมูลต้นทุน จึงกำหนดสมมติฐาน **Gross Margin = 30%** เพื่อประมาณการกำไรขั้นต้น (ใช้เป็น Proxy ในการประเมิน ROI)
    *   **Promotion Flags:** สร้างตัวแปร Dummy (`has_feature`, `has_display`, `has_any_promo`) เพื่อใช้แยกแง่ผลกระทบของกิจกรรมส่งเสริมการขาย

### 3. Quality Assurance Checks
*   **UPC Integrity:** ตรวจสอบสัดส่วน Transaction ที่สูญหายจากการไม่มีข้อมูล Product Master (Unmatched UPCs)
*   **Outlier Detection:** ตรวจสอบยอดขายติดลบ (Returns) หรือยอดขายเป็นศูนย์

---

## Technical Insights & Finding
จากการประมวลผลข้อมูล พบประเด็นสำคัญดังนี้:
1.  **Data Recovery:** อัลกอริทึม Cleaning สามารถกู้คืนข้อมูลขนาดสินค้า (Product Size) จากรายการที่มีปัญหาได้จำนวนมาก ทำให้ครอบคลุมสินค้าในการวิเคราะห์เพิ่มขึ้น
2.  **Promo Complexity:** ข้อมูล Causal ระบุประเภท Feature และ Display ไว้อย่างละเอียด (`feature_desc`, `display_desc`) ซึ่งจำเป็นต้องจัดกลุ่ม (Grouping) เป็น Binary Flag เพื่อลดความซับซ้อนในโมเดล Causal Inference
3.  **Data Completeness:** พบ UPC บางส่วนใน Transaction ที่ไม่มีใน Product Lookup ซึ่งระบบได้ทำการ Flag ไว้เพื่อไม่ให้นำไปคำนวณผิดพลาด

---

## Detailed Action Plan

หลังจากได้ข้อมูล `analysis_ready.csv` แล้ว ขั้นตอนถัดไปคือ:

1.  **Step 1: Promo Incrementality Analysis (`step1_promo_incrementality.py`)**
    *   ใช้ข้อมูลที่ Clean แล้วมาคำนวณหา Baseline Sales (ยอดขายปกติถ้าไม่มีโปรโมชั่น)
    *   เปรียบเทียบยอดขายจริง vs Baseline เพื่อหา "True Lift" (ยอดขายส่วนเพิ่มที่แท้จริง)
2.  **Step 2: Promo Decay & Timing (`step2_promo_decay_timing.py`)**
    *   วิเคราะห์ผลกระทบต่อเนื่องหลังจบโปรโมชั่น (Post-promo dip)
    *   ตรวจสอบความถี่ที่เหมาะสมในการจัดโปรโมชั่น
