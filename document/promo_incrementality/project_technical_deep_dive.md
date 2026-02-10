# Retail Promotion Effectiveness: Causal Incrementality Analysis

## Executive Summary
เอกสารฉบับนี้อธิบายระเบียบวิธีวิจัยและการวิเคราะห์เชิงลึกสำหรับการวัดผล **"ส่วนเพิ่มที่แท้จริง" (Incrementality)** ของกิจกรรมส่งเสริมการขาย เราใช้เทคนิคทางเศรษฐมิติขั้นสูง (Econometrics) คือ **Fixed Effects Panel Regression** เพื่อขจัดปัจจัยรบกวนและระบุผลลัพธ์ที่เป็น Causal Impact อย่างแท้จริง ข้อมูลถูกประมวลผลจาก Transaction ระดับรายวันขึ้นมาเป็น Panel Data ระดับ Store-Week-UPC เพื่อให้เหมาะสมกับการวิเคราะห์ผลกระทบของ Feature, Display, และ Coupon data

---

## Problem Statement
การวัดผลโปรโมชั่นด้วยการเปรียบเทียบยอดขายเฉลี่ย (Simple Average Comparison) ระหว่างช่วงที่มีและไม่มีโปรโมชั่น มักจะทำให้เกิดการตีความผิดพลาด (Misleading Results) เนื่องจาก:
1.  **Selection Bias:** สินค้าที่จัดโปรโมชั่นมักจะเป็นสินค้าที่ขายดีอยู่แล้ว หรือมีการจัดวางในตำแหน่างที่ดี
2.  **Seasonality:** ยอดขายที่เพิ่มขึ้นอาจเกิดจากเทศกาลหรือวันหยุด ไม่ใช่เพราะสื่อโฆษณา
3.  **Store Heterogeneity:** แต่ละสาขามีฐานลูกค้าและยอดขายปกติไม่เท่ากัน

เราต้องการตอบคำถามว่า: *"หากไม่มีโปรโมชั่น ยอดขายจะเป็นเท่าไหร่?"* และ *"ส่วนต่างที่เพิ่มขึ้นมานั้น คุ้มค่ากับต้นทุนหรือไม่?"*

---

## Methodology & Logical Reasoning

### 1. Data Aggregation Strategy
**Logic:** การวิเคราะห์ Causal Effect ต้องทำในระดับหน่วยที่ได้รับการปฏิบัติ (Treatment Unit)
*   เราเปลี่ยนข้อมูล Transaction (รายใบเสร็จ) ให้เป็น **Panel Data (Store-Week-UPC)**
*   เหตุผล: โปรโมชั่น (Feature/Display) ถูกกำหนดในระดับ Store-Week การวิเคราะห์ในระดับนี้ช่วยลด Noise จากพฤติกรรมการซื้อรายบุคคลและทำให้จับผลกระทบรวมได้ชัดเจนกว่า

### 2. Causal Model: Fixed Effects Regression
เราเลือกใช้โมเดล **`log(sales) ~ β·Promo + α(Store) + γ(Week) + ε`**
*   **Log-Log / Log-Linear Transformation:** ใช้ Logarithm กับยอดขาย (`log_sales`) เพื่อลดผลกระทบของ Skewness และเพื่อให้ Coefficient (β) สามารถตีความได้เป็น % Lift
*   **Store Fixed Effects (within-transformation):** ควบคุมปัจจัยคงที่ของแต่ละสาขา (เช่น ขนาดพื้นที่, ทำเล, กำลังซื้อของคนในพื้นที่) เพื่อไม่ให้สาขาที่ขายดีอยู่แล้วมาบิดเบือนผลลัพธ์ว่าโปรโมชั่นดีกว่าจริง
*   **Week Fixed Effects:** ควบคุมปัจจัยด้านเวลา (Trend, Seasonality, Macroeconomics) ที่ส่งผลต่อทุกสาขาเหมือนกัน

### 3. Interaction Effects Analysis
**Logic:** โปรโมชั่นไม่ได้ทำงานแยกกันเสมอไป
*   เราสร้างตัวแปร interaction เช่น `Feature × Display` เพื่อทดสอบสมมติฐาน **Synergy Effect** (ทำคู่กันแล้วผลลัพธ์มากกว่าทำแยกกันรวมกัน หรือ 1+1 > 2)

### 4. Robustness Checks (Validation)
เพื่อให้มั่นใจว่าผลลัพธ์ "เชื่อถือได้" ทางสถิติ:
*   **Placebo Test:** ทำการสุ่มสลับป้าย Treatment (Random Shuffle) แล้วรันโมเดลเดิม ผลลัพธ์ที่ได้ต้อง **ไม่มีนัยสำคัญ (Non-significant)** หากยังพบ effect แสดงว่าโมเดลมี Bias หรือจับ Noise เป็น Signal

---

## Technical Insights & Findings (Anticipated)
จากการรันโมเดล เราสามารถแยกแยะผลกระทบได้ดังนี้:
1.  **High Causal Lift:** โปรโมชั่นประเภท **Display** และ **Feature** มักแสดงความเป็น Causal Effect สูง (เพิ่มยอดขายได้จริงเมื่อเทียบกับ week ปกติของ store นั้นๆ)
2.  **Selection Bias in Coupons:** คูปองอาจแสดงผลลัพธ์ที่ผสมผสาน (Mixed Results) เนื่องจากมักถูกใช้โดยลูกค้าที่ตั้งใจจะซื้อสินค้านั้นอยู่แล้ว (Subsidy to organic sales) มากกว่าการดึงลูกค้าใหม่
3.  **Commodity Sensitivity:** สินค้าบางประเภท (เช่น Pasta Sauce) อาจตอบสนองต่อโปรโมชั่นดีกว่าสินค้าพื้นฐาน (Pasta) เนื่องจากการตัดสินใจซื้อมีความยืดหยุ่น (Elasticity) มากกว่า

---

## Detailed Action Plan

หลังจากรัน `step1_promo_incrementality.py` และได้ผลลัพธ์ใน `output/results/` แล้ว:

1.  **Analyze Leaderboard:** ดูไฟล์ `promo_leaderboard.csv` เพื่อคัดเลือก Top 3 Promo Types ที่ให้ Incremental Profit สูงสุด
2.  **Deep Dive Commodities:** ดู `commodity_promo_effects.csv` เพื่อระบุว่าสินค้ากลุ่มไหนควรเน้นโปรโมชั่นแบบใด
3.  **Optimize Budget:** ใช้ข้อมูลจาก "Budget Reallocation Playbook" ใน Console Output เพื่อปรับลดงบประมาณในกิจกรรมที่ไม่ก่อให้เกิดยอดขายส่วนเพิ่ม (Non-incremental activities)
4.  **Next Step:** ดำเนินการต่อที่ `step2_promo_decay_timing.py` เพื่อดูผลกระทบระยะยาว (Post-promo effect)

---

## Key Knowledge Applied
*   **Econometrics:** Panel Data Analysis, Fixed Effects Model, Heteroskedasticity-Robust Standard Errors (HC1)
*   **Statistics:** Hypothesis Testing (p-value, confidence intervals), Interaction Terms
*   **Data Science:** Feature Engineering (Log transformation, Dummy variables), Robustness Testing (Placebo)
