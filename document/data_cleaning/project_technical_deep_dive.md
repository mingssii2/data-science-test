# Project Technical Deep Dive: Data Cleaning & Preparation (Fixed Cost Model)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness - Data Cleaning Pipeline
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Pandas, NumPy), OS Module
*   **Input Data:** `dh_transactions.csv`, `dh_product_lookup.csv`, `dh_causal_lookup.csv`, `dh_store_lookup.csv`
*   **Output Data:** `clean_data/analysis_ready.csv`, `products_master_with_cost.csv`

## 2. Executive Summary
เอกสารฉบับนี้อธิบายกระบวนการเตรียมและทำความสะอาดข้อมูล (Data Preparation) สำหรับโปรเจกต์วิเคราะห์ประสิทธิภาพโปรโมชั่นค้าปลีก (Retail Promotion Effectiveness) โดยเน้นไปที่การสร้างฐานข้อมูลที่มีความพร้อมสำหรับการวิเคราะห์กำไรที่แท้จริง (True Profitability) ผ่านโมเดลต้นทุนคงที่ (Fixed Cost Model) เพื่อแก้ปัญหาความผันผวนของต้นทุนในข้อมูลดิบ

## 3. Problem Statement (Pain Point)
*   **Fragmented Data:** ข้อมูลกระจัดกระจายอยู่ใน 4 ตารางหลัก (Transactions, Products, Promo, Stores) ทำให้ไม่สามารถวิเคราะห์ความสัมพันธ์ข้ามมิติได้ทันที
*   **Missing Cost Info:** ข้อมูล Transaction เดิมมีเพียงยอดขาย (Sales) แต่ไม่มีต้นทุนสินค้า (Cost) ทำให้ไม่สามารถคำนวณกำไร (Profit) ได้
*   **Dirty Data:** ข้อมูลขนาดสินค้า (Product Size) มีความไม่สม่ำเสมอ และอาจมี Missing Values ในบางจุด
*   **Dynamic Pricing Noise:** ราคาขายต่อหน่วย (Unit Price) มีความผันผวนสูงจากการลดราคา ทำให้ยากต่อการหากราคาตั้งต้น (Regular Price) ที่แท้จริง

## 4. Methodology & Logical Reasoning

### 4.1 Data Understanding & Loading
โหลดข้อมูลจาก 4 แหล่งหลักเพื่อทำความเข้าใจโครงสร้าง:
1.  **Transactions:** ข้อมูลการซื้อขายรายสัปดาห์
2.  **Products:** รายละเอียดสินค้า (UPC, Commodity, Brand, Size)
3.  **Causal:** ข้อมูลการส่งเสริมการขาย (Feature, Display)
4.  **Stores:** ข้อมูลร้านค้าและภูมิภาค

### 4.2 Product Size Standardization ("The OZ Logic")
*   **Context:** ข้อมูลขนาดสินค้า (Product Size) ในระบบมีความหลากหลายและไม่เป็นมาตรฐาน (เช่น "16 OZ", "1 LB", "16.0 OZ", "KH# 16 OZ") ทำให้ไม่สามารถเปรียบเทียบราคาต่อหน่วย (Price per Unit) ได้อย่างถูกต้อง
*   **Cleaning Rules Implemented:**
    1.  **Unit Conversion:** แปลงหน่วยทั้งหมดให้เป็น **Ounces (OZ)** (เช่น 1 LB -> 16 OZ)
    2.  **Noise Removal:** ตัด Prefix/Suffix ที่ไม่จำเป็น (เช่น "KH#", "P", "CT")
    3.  **Fraction Handling:** แปลงเลขเศษส่วน (เช่น "1/2") ให้เป็นทศนิยม (".5")
    4.  **Typo Correction:** แก้ไขคำผิดที่พบบ่อย (เช่น "0Z" เป็น "OZ")
*   **Outcome:** สินค้า 99% มีขนาดมาตรฐานเป็น OZ ทำให้คำนวณ Price/OZ ได้แม่นยำ

### 4.3 Data Merging Strategy
ทำการ Merge ข้อมูลด้วยกลยุทธ์ `Left Join` โดยยึด Transaction เป็นศูนย์กลาง:
*   `Transactions` + `Products` (on UPC)
*   `+ Causal` (on UPC, Store, Week)
*   `+ Stores` (on Store)
*   **Reasoning:** เพื่อรักษาทุก Transaction ไว้ และเติม Attributes ให้ครบถ้วน หากไม่มีข้อมูล Promo ในสัปดาห์นั้นๆ ให้เติมเป็น "Not on Feature/Display"

### 4.4 Feature Engineering: Fixed Cost Model Implementation (Highlight)
ส่วนที่ซับซ้อนและสำคัญที่สุดคือการประมาณการต้นทุนสินค้า (Unit Cost) เพื่อหา True Profit:

1.  **Base Margin Determination:**
    *   กำหนด Margin เริ่มต้นตามประเภทสินค้า (Commodity) โดยอ้างอิง Industry Benchmark (เช่น Syrups 40%, Pasta 30%)
    *   **Private Label Logic:** เพิ่ม Bonus Margin อีก 10% สำหรับสินค้า Private Label เนื่องจากไม่มีค่าการตลาดและ Supply Chain สั้นกว่า

2.  **Regular Price Estimation (The 95th Percentile Rule):**
    *   ใช้เทคนิค `Quantile(0.95)` ของ Unit Price ในแต่ละ UPC เพื่อหาราคาปกติ
    *   **Reasoning:** การใช้ค่า Max อาจเจอ Outlier ที่ผิดปกติ (แพงเกินจริง) ส่วนการใช้ Mean/Median จะถูกดึงลงต่ำด้วยช่วงลดราคา ดังนั้น 95th Percentile จึงเป็นตัวแทนของราคาเต็ม (Regular Price) ที่น่าเชื่อถือที่สุด

3.  **Fixed Unit Cost Calculation:**
    *   สูตร: `Unit Cost = Regular Price * (1 - Margin %)`
    *   **Reasoning:** เราสมมติว่าต้นทุนสินค้าคงที่ (Fixed Cost) ไม่ผันผวนตามโปรโมชั่น ทำให้เราเห็นภาพกำไรที่ลดลงจริงเมื่อมีการทำส่วนลด

4.  **True Profit Calculation:**
    *   สูตร: `Gross Profit = Sales - (Units * Unit Cost)`
    *   ช่วยให้ระบุ Transaction ที่ "ขาดทุน" (Deep Discount) ได้อย่างแม่นยำ

## 5. Technical Insights & Findings
*   **Negative Profit Discovery:** พบ Transaction จำนวนหนึ่งที่มีผลกำไรติดลบ ซึ่งสะท้อนถึงการทำ Deep Discount ที่ราคาขายต่ำกว่าต้นทุนสินค้าจริง
*   **Data Completeness:** สามารถคำนวณ Unit Cost ให้กับสินค้าส่วนใหญ่ได้ ทำให้ Data Set มีความสมบูรณ์พร้อมสำหรับการวิเคราะห์ ROI ใน Step ถัดไป

## 6. Key Knowledge Applied
*   **Data Wrangling:** Merging, Handling Missing Values, String Manipulation
*   **Statistical Estimation:** Percentile-based estimation for Regular Price
*   **Domain Knowledge:** Retail Margin Logic & Private Label Economics

## 7. Detailed Action Plan
1.  **Load Data:** อ่านไฟล์ CSV ทั้ง 4 ไฟล์
2.  **Clean Product Size:** ลบช่องว่างและจัด Format
3.  **Merge Dataframes:** รวมตารางตาม Key ที่กำหนด
4.  **Apply Cost Logic:** คำนวณ Margin -> Regular Price -> Unit Cost -> Profit
5.  **Create Flags:** สร้าง dummy patterns สำหรับ Promo (Feature, Display, Coupon)
6.  **Export:** บันทึกไฟล์ `analysis_ready.csv` ลง `output/clean_data/`

---
