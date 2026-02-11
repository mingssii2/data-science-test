# Project Technical Deep Dive: Promo Incrementality Analysis (Step 1)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness - Incrementality & Profit Model
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Statsmodels, Pandas, NumPy), Causal Inference (Fixed Effects)
*   **Input Data:** `clean_data/analysis_ready.csv` (Created in Step 0)
*   **Output Data:** `detailed_promo_leaderboard.csv`, `model_coefficients.csv`, `model_interaction_effects.csv`, `robustness_placebo.json`

## 2. Executive Summary
เอกสารฉบับนี้เจาะลึกระเบียบวิธีวิจัยและการวิเคราะห์เชิงปริมาณเพื่อวัดผล **"กำไรส่วนเพิ่ม" (Incremental Profit)** จากกิจกรรมส่งเสริมการขาย เราต่อยอดจากข้อมูลต้นทุนคงที่ (Fixed Cost Model) ใน Step 0 มาสู่การสร้าง **Fixed Effects Panel Regression Model** ที่มีความแม่นยำสูง เพื่อแยกแยะผลกระทบของโปรโมชั่นออกจากปัจจัยฤดูกาลและพฤติกรรมร้านค้า ทำให้สามารถจัดลำดับความสำคัญของกลยุทธ์การตลาดตาม "กำไรที่แท้จริง" ไม่ใช่แค่ยอดขาย

## 3. Problem Statement (The "Sales Lift" Trap)
การวัดผลแบบดั้งเดิมที่ดูเพียง **Sales Lift** (ยอดขายที่เพิ่มขึ้น) มักนำไปสู่การตัดสินใจที่ผิดพลาด:
1.  **Ignoring Costs:** โปรโมชั่นที่สร้างยอดขายสูงสุดมักมาพร้อมต้นทุนส่วนลดที่สูงที่สุด จนอาจทำให้ **"ขาดทุนกำไร" (Profit Erosion)**
2.  **Cannibalization:** การทำโปรโมชั่นซ้อนกัน (Interaction) อาจแย่งยอดขายกันเองแทนที่จะส่งเสริมกัน
3.  **Confounding Factors:** ยอดขายที่สูงอาจเกิดจากเทศกาล (Seasonality) หรือทำเลร้าน (Store Effect) ไม่ใช่เพราะโปรโมชั่น

**Goal:** เปลี่ยนคำถามจาก *"โปรโมชั่นไหนขายดีสุด?"* เป็น **"โปรโมชั่นไหนทำกำไรเข้าบริษัทมากที่สุด?"**

## 4. Methodology & Logical Reasoning

### 4.1 Data Preparation (Panel Aggregation)
*   **Transformation:** แปลงข้อมูล Transaction เป็นระดับ **Store-Week-UPC** (Panel Data)
*   **Variables:**
    *   `log_sales`: Natural Log of Dollar Sales (Dependent Variable)
    *   `log_unit_price`: Price Elasticity measure
    *   `Feature/Display/Coupon`: Binary treatment flags
*   **Unit Cost Integration:** นำข้อมูล `unit_cost` ที่คำนวณไว้ใน Step 0 มารวมด้วยเพื่อเตรียมคำนวณกำไร

### 4.2 Causal Model: Two-Way Fixed Effects (TWFE)
ใช้โมเดล **OLS Regression** โดยมีการควบคุม Fixed Effects สองมิติ:
`log_sales ~ β·Promo + β·Price + α(Store) + γ(Week) + ε`

*   **Store Fixed Effects (α):** กำจัด Bias จากทำเลและขนาดร้านค้า (Time-invariant store characteristics)
*   **Week Fixed Effects (γ):** กำจัด Bias จากฤดูกาลและเทรนด์ตลาด (Time-varying shocks)
*   **Robust Standard Errors (HC1):** ใช้ Heteroskedasticity-Consistent cov_type เพื่อความแม่นยำในการทดสอบนัยสำคัญ (P-value)

### 4.3 From Sales Lift to Incremental Profit (The Core Logic)
นี่คือหัวใจสำคัญของ Step 1 เราไม่ได้หยุดแค่ % Lift แต่แปลงเป็นตัวเงิน:
1.  **Calculate Incremental Sales:** `Base Sales * Lift % / (1 + Lift %)` (Derived from Log Model)
2.  **Calculate Incremental Units:** `Incremental Sales / Average Unit Price`
3.  **Calculate Incremental Cost:** `Incremental Units * Fixed Unit Cost` (Cost remains const per unit)
4.  **Calculate Incremental Profit:** `Incremental Sales - Incremental Cost`

*   **Logic:** วิธีนี้ช่วยให้เราเห็นว่า โปรโมชั่นที่ Lift สูง (เช่น ลด 50%) อาจให้กำไรน้อยกว่าโปรโมชั่นที่ Lift กลางๆ แต่ Margin ดีกว่า

### 4.4 Interaction Effects (Synergy Analysis)
ทดสอบสมมติฐานว่าการทำ Feature คู่กับ Display ช่วยเพิ่มยอดขายแบบทวีคูณหรือไม่:
*   สร้างตัวแปร `Feature_x_Display`
*   ถ้า Coefficient เป็นบวกและ Significant = **Synergy** (1+1 > 2)
*   ถ้าเป็นลบ = **Cannibalization/Diminishing Returns** (ทำคู่กันเปลืองงบเปล่าๆ)

## 5. Technical Insights & Findings
*   **Profit Leaderboard:** โมเดลสามารถจัดลำดับ Tactic โดยเรียงตาม "Incremental Profit per Occasion" ได้สำเร็จ ช่วยชี้เป้ากิจกรรมที่ "ทำแล้วรวย" vs "ทำแล้วเหนื่อยฟรี"
*   **Commodity Sensitivity:** สินค้าแต่ละประเภทตอบสนองไม่เท่ากัน (ดู `commodity_lift.csv`) เช่น สินค้ากลุ่ม Commodity (Pasta) อาจต้องการส่วนลดน้อยกว่าสินค้ากลุ่ม Impulse (Snacks) เพื่อกระตุ้นยอดขายเท่ากัน
*   **Robustness:** ผลการทดสอบ **Placebo Test** (สลับข้อมูลมั่ว) พบว่าไม่มีนัยสำคัญ ยืนยันว่าผลลัพธ์จากโมเดลหลักเป็น "ของจริง" (True Signal)

## 6. Key Knowledge Applied
*   **Econometrics:** Fixed Effects Model, Within-Transformation, Log-Log Elasticity
*   **Financial Analysis:** Contribution Margin assessment, Profitability Modeling using Fixed Cost assumptions
*   **Statistical Validation:** P-value scrutiny (< 0.05), Placebo Testing, Sensitivity Analysis on Margin assumptions

## 7. Detailed Action Plan
1.  **Review Leaderboard:** เปิดไฟล์ `detailed_promo_leaderboard.csv` เพื่อดูอันดับกำไร
2.  **Assess Synergies:** ตรวจสอบ `model_interaction_effects.csv` เพื่อดูว่าควรจัด Feature คู่ Display หรือไม่
3.  **Check Sensitivity:** ดู `sensitivity_analysis.csv` เพื่อประเมินความเสี่ยงหาก Margin เปลี่ยนแปลง
4.  **Next Step:** นำผลลัพธ์ไปสู่ **Step 2 (Promo Decay & Timing)** เพื่อดูว่ากำไรที่ได้มาวันนี้ จะส่งผลเสียในสัปดาห์หน้าหรือไม่ (Post-promo dip)

---
