# Project Technical Deep Dive: Data Cleaning & Preparation (Fixed Cost Model)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness - Data Cleaning Pipeline
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Pandas, NumPy, Re), OS Module
*   **Input Data:** `dh_transactions.csv`, `dh_product_lookup.csv`, `dh_causal_lookup.csv`, `dh_store_lookup.csv`
*   **Output Data:** `clean_data/analysis_ready.csv`, `clean_data/products_master_with_cost.csv`

## 2. Executive Summary
เอกสารฉบับนี้อธิบายกระบวนการเตรียมและทำความสะอาดข้อมูล (Data Preparation) สำหรับโปรเจกต์วิเคราะห์ประสิทธิภาพโปรโมชั่นค้าปลีก โดยเน้นไปที่การสร้างฐานข้อมูลที่มีความพร้อมสำหรับการวิเคราะห์ **กำไรที่แท้จริง (True Profitability)** ผ่าน **โมเดลต้นทุนคงที่ (Fixed Cost Model)** เพื่อแก้ปัญหาการขาดข้อมูลต้นทุนในข้อมูลดิบ

Pipeline นี้ครอบคลุมตั้งแต่การโหลดข้อมูล 4 ตาราง → ทำความสะอาด → Merge → คำนวณต้นทุนและกำไร → สร้าง Treatment Flags → ส่งออกไฟล์พร้อมวิเคราะห์

## 3. Problem Statement (Pain Point)
*   **Fragmented Data:** ข้อมูลกระจัดกระจายอยู่ใน 4 ตารางหลัก (Transactions, Products, Promo/Causal, Stores) ทำให้ไม่สามารถวิเคราะห์ความสัมพันธ์ข้ามมิติได้ทันที
*   **Missing Cost Info:** ข้อมูล Transaction เดิมมีเพียงยอดขาย (`dollar_sales`) และจำนวนหน่วย (`units`) แต่ไม่มีต้นทุนสินค้า (Cost) ทำให้ไม่สามารถคำนวณกำไร (Profit) ได้
*   **Dynamic Pricing Noise:** ราคาขายต่อหน่วย (Unit Price) มีความผันผวนสูงจากการลดราคาในช่วงโปรโมชั่น ทำให้ยากต่อการหาราคาตั้งต้น (Regular Price) ที่แท้จริง
*   **Missing Promo Context:** ข้อมูล Feature/Display/Coupon อยู่คนละตาราง ต้องรวมเข้ากับ Transaction ก่อนจึงจะวิเคราะห์ผลโปรโมชั่นได้

## 4. Methodology & Logical Reasoning

### 4.1 Data Understanding & Loading
โหลดข้อมูลจาก 4 แหล่งหลัก (folder `data/`):
1.  **Transactions** (`dh_transactions.csv`): ข้อมูลการซื้อขายรายสัปดาห์ — มี `upc`, `store`, `week`, `dollar_sales`, `units`
2.  **Products** (`dh_product_lookup.csv`): รายละเอียดสินค้า — `upc`, `commodity`, `brand`, `product_size`
3.  **Causal/Promo** (`dh_causal_lookup.csv`): ข้อมูลส่งเสริมการขาย — `feature_desc`, `display_desc` (ระดับ UPC-Store-Week)
4.  **Stores** (`dh_store_lookup.csv`): ข้อมูลร้านค้าและภูมิภาค

### 4.2 Product Size Cleaning
*   **สิ่งที่ทำจริงใน Code:** ใช้ `.str.strip()` เพื่อตัดช่องว่างหัว-ท้ายของ `product_size` และเก็บค่าเดิมไว้ใน `product_size_original` เพื่อ Traceability
*   **Reasoning:** ข้อมูล Product Size ที่มีช่องว่างส่วนเกินอาจทำให้การ Merge หรือ Groupby ผิดพลาด — การ Strip เป็นขั้นตอน Defensive Cleaning ที่จำเป็น

### 4.3 Data Merging Strategy
ทำการ Merge ข้อมูลด้วยกลยุทธ์ **Left Join** โดยยึด Transaction เป็นศูนย์กลาง:
1.  `Transactions` + `Products` → join on `upc`
2.  `+ Causal` → join on `upc`, `store`, `week` (เลือกเฉพาะ `feature_desc`, `display_desc`)
3.  `+ Stores` → join on `store`

*   **Reasoning:** ใช้ Left Join เพื่อรักษาทุก Transaction ไว้ หากสัปดาห์ไหนไม่มีข้อมูล Promo ให้เติมเป็น:
    *   `feature_desc` → `"Not on Feature"`
    *   `display_desc` → `"Not on Display"`

### 4.4 Unit Price Calculation
*   สูตร: `unit_price = dollar_sales / units` (เมื่อ `units > 0`, มิฉะนั้นเป็น `NaN`)
*   ใช้ `np.where()` เพื่อป้องกัน Division by Zero

### 4.5 Feature Engineering: Fixed Cost Model Implementation (ส่วนสำคัญที่สุด)
การประมาณการต้นทุนสินค้า (Unit Cost) เพื่อหา True Profit ประกอบด้วย 4 ขั้นตอน:

**Step 1 — Base Margin Determination:**
*   **New Logic (Post-Audit Fix):** แทนที่จะใช้ Margin แบบคงที่ตามสินค้า (ซึ่งเสี่ยงต่อความผิดพลาด/Bias) เราเปลี่ยนมาใช้ **Uniform Base Margin + Multiplier** ตามคำแนะนำของทีม Audit
*   **National Brand (NB):** กำหนด Base Margin = **25%** (0.25) สำหรับทุกสินค้า
*   **Private Label (PL):** ใช้ Multiplier **1.25x** ของ NB (25% × 1.25 = **31.25%**) สะท้อนกำไรที่สูงกว่าของสินค้า House Brand

*   **Private Label Logic:** ใช้ Logic **Multiplier 1.25x** (ไม่ใช่ Fixed Bonus) เพื่อสะท้อนโครงสร้างต้นทุนที่ต่ำกว่าของสินค้า House Brand อย่างสมเหตุสมผล (31.25% vs 25%)
*   การคำนวณทำที่ระดับ Product Level ก่อน แล้ว Merge กลับมาที่ Transaction Level (Optimization)

**Step 2 — Regular Price Estimation (95th Percentile Rule):**
*   สูตร: `regular_price = groupby('upc')['unit_price'].quantile(0.95)`
*   กรองราคาที่ `> 0` และ `< 100` ก่อนคำนวณ เพื่อตัด Outlier สุดขั้ว
*   **Reasoning:** ค่า Max อาจเจอ Outlier ที่ผิดปกติ, Mean/Median ถูกดึงลงต่ำด้วยช่วงลดราคา → 95th Percentile จึงเป็นตัวแทนของ "ราคาเต็ม" ที่น่าเชื่อถือที่สุด
*   Fallback: หากไม่มีค่า 95th Percentile ให้ใช้ `unit_price` จริงแทน

**Step 3 — Fixed Unit Cost Calculation:**
*   สูตร: `unit_cost = regular_price × (1 - base_margin_pct)`
*   **Reasoning:** สมมติว่าต้นทุนสินค้าคงที่ (Fixed Cost) ไม่ผันผวนตามโปรโมชั่น ทำให้เห็นภาพกำไรที่เปลี่ยนแปลงจริงเมื่อมีส่วนลด

**Step 4 — True Profit Calculation:**
*   สูตร: `gross_profit_true = dollar_sales - (units × unit_cost)`
*   ช่วยให้ระบุ Transaction ที่ **"ขาดทุน" (Negative Profit)** จาก Deep Discount ได้ทันที

### 4.6 Treatment Flags (Promo Indicators)
สร้าง Binary Flags สำหรับการวิเคราะห์ใน Step ถัดไป:
*   `has_feature` = 1 ถ้า `feature_desc ≠ "Not on Feature"`
*   `has_display` = 1 ถ้า `display_desc ≠ "Not on Display"`
*   `has_any_promo` = 1 ถ้ามี Feature **หรือ** Display **หรือ** Coupon อย่างใดอย่างหนึ่ง

## 5. Technical Insights & Findings
*   **Negative Profit Discovery:** พบ Transaction จำนวนหนึ่งที่มีกำไรติดลบ — สะท้อนถึง Deep Discount ที่ราคาขายต่ำกว่าต้นทุนสินค้าจริง (เป็นสัญญาณเตือนสำคัญ)
*   **Data Completeness:** สามารถคำนวณ `unit_cost` ให้กับสินค้าส่วนใหญ่ได้สำเร็จ ทำให้ Dataset พร้อมสำหรับ ROI Analysis
*   **Product Master Export:** ส่งออก `products_master_with_cost.csv` แยกต่างหาก เพื่อให้ทีมอื่นดึงข้อมูลต้นทุนไปใช้ได้โดยไม่ต้องรัน Pipeline ใหม่

## 6. Key Knowledge Applied
*   **Data Wrangling:** Multi-table Merging (Left Join), Handling Missing Values (`fillna`)
*   **Statistical Estimation:** Percentile-based estimation สำหรับ Regular Price
*   **Domain Knowledge:** Retail Margin Logic, Private Label Economics, COGS Approximation
*   **Feature Engineering:** Binary Treatment Flags สำหรับ Causal Inference ใน Step ถัดไป

## 7. Challenges & Solutions
| ความท้าทาย | วิธีแก้ |
|------------|---------|
| ไม่มีข้อมูล Cost จริงในข้อมูลดิบ | ใช้ Standardized Margin Model (NB 25% / PL 31.25%) เพื่อลด Bias |
| Regular Price ผันผวนจากโปรโมชั่น | ใช้ 95th Percentile ของ Unit Price per UPC |
| Division by Zero ตอนคำนวณ Unit Price | ใช้ `np.where(units > 0, ...)` กรองก่อน |
| Missing Promo Data ในบางสัปดาห์ | Fill ด้วย "Not on Feature/Display" แล้วสร้าง Binary Flag |

## 8. Detailed Action Plan
1.  **Load Data:** อ่านไฟล์ CSV ทั้ง 4 ไฟล์จาก `data/`
2.  **Clean Products:** Strip whitespace ของ `product_size`
3.  **Merge Dataframes:** รวมตาราง Transaction → Products → Causal → Stores
4.  **Calculate Unit Price:** `dollar_sales / units`
5.  **Apply Cost Logic:** Margin → Regular Price (P95) → Unit Cost → True Profit
6.  **Create Treatment Flags:** `has_feature`, `has_display`, `has_any_promo`
7.  **Export:** บันทึก `analysis_ready.csv` + `products_master_with_cost.csv` ลง `output/clean_data/`

---
