# Project Technical Deep Dive: Promo Incrementality Analysis (Step 1)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness - Incrementality & Profit Model
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Statsmodels OLS, Pandas, NumPy), Causal Inference (Two-Way Fixed Effects)
*   **Input Data:** `clean_data/analysis_ready.csv` (สร้างจาก Step 0)
*   **Output Data:**
    *   `results/model_coefficients.csv` — ค่า Coefficient ของโมเดลหลัก
    *   `results/detailed_promo_leaderboard.csv` — จัดลำดับ Tactic ตามกำไรส่วนเพิ่ม
    *   `results/model_interaction_effects.csv` — ผล Synergy/Cannibalization
    *   `results/commodity_lift.csv` — Lift % แยกตาม Commodity
    *   `results/desc_raw_lift.csv` — Raw Lift (Descriptive)
    *   `results/sensitivity_analysis.csv` — Sensitivity ต่อ Margin Assumption
    *   `results/robustness_placebo.json` — ผลทดสอบ Placebo
    *   `results/model_summary.json` — สรุปผลโมเดล

## 2. Executive Summary
เอกสารฉบับนี้เจาะลึกระเบียบวิธีวิจัยและการวิเคราะห์เชิงปริมาณเพื่อวัดผล **"กำไรส่วนเพิ่ม" (Incremental Profit)** จากกิจกรรมส่งเสริมการขาย เราต่อยอดจาก Fixed Cost Model ใน Step 0 มาสู่การสร้าง **Two-Way Fixed Effects Panel Regression** ที่ควบคุม Store FE และ Week FE เพื่อแยกผลกระทบของโปรโมชั่นออกจากปัจจัยภายนอก

**ผลลัพธ์หลัก (จริง):**
*   **Display** เพิ่มยอดขาย **+41.56%** (มากที่สุด)
*   **Feature** เพิ่มยอดขาย **+17.48%**
*   **Coupon** เพิ่มยอดขาย **+13.34%**
*   **Within R² = 0.3264** — โมเดลอธิบาย Variation ได้ ~33% หลัง Fix Effects
*   **Placebo Test: PASS** — ยืนยันว่า Signal ไม่ใช่ Noise

## 3. Problem Statement (The "Sales Lift" Trap)
การวัดผลแบบดั้งเดิมที่ดูเพียง **Sales Lift** มักนำไปสู่การตัดสินใจที่ผิดพลาด:
1.  **Ignoring Costs:** โปรโมชั่นที่สร้างยอดขายสูงสุดมักมาพร้อมต้นทุนส่วนลดที่สูง จนอาจ **"ขาดทุนกำไร" (Profit Erosion)**
2.  **Cannibalization:** การทำโปรโมชั่นหลายอย่างซ้อนกัน (Interaction) อาจแย่งยอดขายกันเองแทนที่จะส่งเสริมกัน
3.  **Confounding Factors:** ยอดขายที่สูงอาจเกิดจากเทศกาล (Seasonality) หรือทำเลร้าน (Store Effect) ไม่ใช่เพราะโปรโมชั่น

**Goal:** เปลี่ยนคำถามจาก *"โปรโมชั่นไหนขายดีสุด?"* เป็น **"โปรโมชั่นไหนทำกำไรเข้าบริษัทมากที่สุด?"**

## 4. Methodology & Logical Reasoning

### 4.1 Data Preparation (Panel Aggregation)
*   **Transformation:** แปลง Transaction เป็นระดับ **Store-Week-UPC-Commodity-Brand** (Panel Data)
*   **Aggregation:** Sum (`dollar_sales`, `units`, `gross_profit_true`, `const_cost_of_goods`), Max (Promo flags), Mean (`unit_cost`)
*   **Variables สำคัญ:**
    *   `log_sales` = `log1p(dollar_sales)` — Dependent Variable
    *   `log_unit_price` = `log1p(unit_price)` — Price Elasticity measure
    *   Feature/Display/Coupon = Binary treatment dummies (สร้างจาก `feature_desc`, `display_desc`)

### 4.2 Causal Model: Two-Way Fixed Effects (TWFE)
ใช้โมเดล **OLS Regression** ด้วย Within-Transformation:

```
log_sales ~ β₁·Feature + β₂·Display + β₃·Coupon + β₄·log_price + α(Store) + γ(Week) + ε
```

*   **Store Fixed Effects (α):** กำจัด Bias จากทำเลและขนาดร้าน (Time-invariant characteristics)
*   **Week Fixed Effects (γ):** กำจัด Bias จากฤดูกาลและเทรนด์ตลาด
*   **Implementation:** ใช้ Vectorized Demeaning — สำหรับแต่ละตัวแปร:
    `x_within = x - store_mean - week_mean + grand_mean`
*   **Robust SE (HC1):** ใช้ Heteroskedasticity-Consistent Standard Errors

### 4.3 From Sales Lift to Incremental Profit (The Core Logic)
นี่คือหัวใจสำคัญ — แปลง % Lift เป็นเงินจริง:
1.  **Lift % →** `(exp(coefficient) - 1) × 100`
2.  **Base Sales =** `Avg Treated Sales / (1 + Lift %)`
3.  **Incremental Sales =** `Avg Treated Sales - Base Sales`
4.  **Incremental Units =** `Incr Sales / Avg Unit Price`
5.  **Incremental Cost =** `Incr Units × Avg Unit Cost` (Fixed Cost จาก Step 0)
6.  **Incremental Profit =** `Incr Sales - Incr Cost`

*   **Logic:** วิธีนี้ช่วยให้เห็นว่า โปรโมชั่นที่ Lift สูง (เช่น ลด 50%) อาจให้กำไรน้อยกว่าโปรโมชั่นที่ Lift กลางๆ แต่ Margin ดีกว่า

### 4.4 Interaction Effects (Synergy Analysis)
ทดสอบว่าการทำ Feature คู่กับ Display ช่วยเพิ่มยอดขายแบบทวีคูณหรือไม่:
*   สร้างตัวแปร Interaction: `Feature × Display` (Top 2 ของแต่ละประเภท)
*   ถ้า Coefficient เป็น **บวก** + Significant →  **Synergy** (1+1 > 2)
*   ถ้า Coefficient เป็น **ลบ** → **Diminishing Returns** (ทำคู่กันเปลืองงบ)
*   คำนวณ Incremental Profit สำหรับ Interaction ด้วย (ดูจาก Treated = rows ที่ทั้งสองเป็น 1)

### 4.5 Commodity-Level Analysis
รัน Fixed Effects Model แยกสำหรับแต่ละ Commodity:
*   **Reasoning:** สินค้าแต่ละประเภทมี Price Elasticity และ Promo Sensitivity ต่างกัน
*   ข้าม Commodity ที่มี observations < 100 (too small)
*   ผลลัพธ์: Lift % + Incremental Profit per Tactic per Commodity → `commodity_lift.csv`

### 4.6 Robustness Tests
**Placebo Test:**
*   สุ่มสลับ (Permute) ค่า Promo columns แล้วรันโมเดลใหม่
*   **ผลลัพธ์: PASS** → ไม่มีตัวแปร Placebo ที่ Significant ยืนยันว่าผลจากโมเดลหลักเป็น "ของจริง"

**Sensitivity Analysis (Margin Scenarios):**
*   ทดสอบ 4 สมมติฐาน Margin: 15%, 20%, 30%, 40%
*   คำนวณ Incremental Profit ใหม่สำหรับ Top 3 Tactics ในแต่ละ Scenario
*   **Purpose:** ประเมินว่าถ้า Margin จริงต่างจากสมมติฐาน ผลจะเปลี่ยนแค่ไหน

## 5. Technical Insights & Findings (ตัวเลขจริง)
*   **Main Model Results (3,473,103 observations):**

| Tactic | Coefficient | Lift % | P-value | Significant |
|--------|-------------|--------|---------|-------------|
| Display | 0.3476 | **+41.56%** | 0.000 | ✅ |
| Feature | 0.1611 | **+17.48%** | 0.000 | ✅ |
| Coupon | 0.1252 | **+13.34%** | 0.000 | ✅ |
| Price (Elasticity) | 0.8028 | — | 0.000 | ✅ |

*   **Profit Leaderboard:** จัดลำดับ Tactic ตาม "Incremental Profit per Occasion" สำเร็จ → ชี้เป้ากิจกรรมที่ "ทำแล้วรวย" vs "ทำแล้วเหนื่อยฟรี"
*   **Commodity Sensitivity:** สินค้าแต่ละประเภทตอบสนองไม่เท่ากัน (เช่น Pasta อาจต้องส่วนลดน้อยกว่า Snacks)

## 6. Visual Analysis & Chart Interpretation
Script `step1_visualizations.py` สร้างกราฟ 8 ชนิดเพื่อยืนยันผลลัพธ์:

### 6.1 Foundational Charts
*   **00_causal_dag.png (Causal Graph):** แสดงสมมติฐานของโมเดล (DAG) ว่า Sales ถูกกระทบโดย Promo, Price, Seasonality และ Store Characteristics อย่างไร
*   **01_raw_lift.png (Descriptive):** กราฟแท่งเบื้องต้นเปรียบเทียบยอดขายเฉลี่ย (Promo vs Non-Promo) — *ใช้ดู Trend หยาบๆ ห้ามใช้อ้างอิงผลลัพธ์จริง*

### 6.2 Key Result Charts
*   **02_causal_sales_lift.png (Volume Leaderboard):**
    *   แสดง % Lift ที่แท้จริงหลังขจัด Seasonality แล้ว
    *   **Insight:** Display ชนะขาด (+41.56%) ในแง่การปั่นยอดขาย
*   **03_incremental_profit_leaderboard.png (Profit Leaderboard):**
    *   แสดงกำไรส่วนเพิ่ม (Net Profit) ต่อการจัดโปรฯ 1 ครั้ง
    *   **Insight:** ต้องดูว่า Display ยังคงเป็นที่ 1 หรือไม่เมื่อหัก Cost? (ถ้ากราฟแท่งเป็นสีเขียว = กำไร, สีแดง = ขาดทุน)

### 6.3 Advanced Strategic Charts
*   **04_interaction_heatmap.png (Synergy):**
    *   แกน X/Y คือ Feature และ Display
    *   สีเข้ม = ค่า Lift ที่สูงกว่าผลรวมปกติ (Synergy)
    *   **Action:** จบคู่โปรฯ ที่อยู่ในโซนสีเข้มเขียว/น้ำเงิน
*   **05_commodity_heatmap.png (Sensitivity):**
    *   Heatmap แยกรายสินค้า (Commodity)
    *   **Insight:** สินค้าบางตัว (เช่น Pasta Sauce) อาจตอบสนองต่อ Display ดีกว่า Feature ชัดเจน

### 6.4 Decision Support Charts
*   **07_efficiency_matrix.png (Strategy Quadrants):**
    *   **X-axis:** Sales Lift % (ความแรง)
    *   **Y-axis:** Incremental Profit $ (ความรวย)
    *   **Quadrants:**
        *   ↗️ **Stars:** ควรทำต่อ (กำไรดี ขายดี)
        *   ↘️ **Traffic Drivers:** ขายดีแต่กำไรน้อย (ใช้ดึงคน)
        *   ↖️ **Margin Builders:** ขายน้อยแต่กำไรดี
        *   ↙️ **Underperformers:** ควรเลิกทำ/ปรับปรุง
*   **08_profit_waterfall.png (Profit Breakdown):**
    *   แสดงที่มาของกำไร: `Volume Gain` (แท่งเขียว) - `Discount Cost` (แท่งแดง) = `Net Profit` (แท่งน้ำเงิน)
    *   ช่วยอธิบายผู้บริหารว่าทำไมยอดขายพุ่งแต่กำไรลด (เพราะแท่งแดงยาวกว่าแท่งเขียว)

## 7. Key Knowledge Applied
*   **Econometrics:** Two-Way Fixed Effects Model, Within-Transformation, Log-Log Elasticity
*   **Causal Inference:** Treatment Effect Estimation, Confounding Control via Fixed Effects
*   **Financial Analysis:** Contribution Margin, Profitability Modeling (Fixed Cost assumptions)
*   **Statistical Validation:** P-value scrutiny (< 0.05), Placebo Testing, Sensitivity Analysis, Robust SE (HC1)

## 8. Challenges & Solutions
| ความท้าทาย | วิธีแก้ |
|------------|---------|
| Feature/Display desc มีหลายรูปแบบ | สร้าง Dummy variable แยกสำหรับแต่ละ Description |
| Interaction ระหว่าง Promo Types เยอะเกินไป | จำกัดแค่ Top 2 Feature × Top 2 Display |
| Commodity บางประเภทมีข้อมูลน้อย | ข้ามถ้า observations < 100 |
| ไม่รู้ว่า Margin สมมติถูกต้องแค่ไหน | ทำ Sensitivity Analysis 4 สมมติฐาน |

## 9. Detailed Action Plan
1.  **Review Leaderboard:** เปิด `detailed_promo_leaderboard.csv` → ดูอันดับกำไรส่วนเพิ่มของแต่ละ Tactic
2.  **Assess Synergies:** ตรวจสอบ `model_interaction_effects.csv` → ว่าควรจัด Feature คู่ Display หรือไม่
3.  **Commodity Deep Dive:** ดู `commodity_lift.csv` → เพื่อปรับ Strategy ตามกลุ่มสินค้า
4.  **Check Sensitivity:** ดู `sensitivity_analysis.csv` → ประเมินความเสี่ยงหาก Margin เปลี่ยน
5.  **Next Step:** นำผลลัพธ์ไปสู่ **Step 2 (Promo Decay & Timing)** → ดูว่ากำไรที่ได้มาวันนี้จะส่งผลเสียในสัปดาห์หน้าหรือไม่ (Post-promo dip)

---
