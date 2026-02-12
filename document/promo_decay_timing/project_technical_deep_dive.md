# Project Technical Deep Dive: Promo Decay & Timing Optimizer (Step 2)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness — Promo Decay & Timing Analysis
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Statsmodels OLS, Pandas, NumPy, Matplotlib, Seaborn), Event Study Design, Clustered SE
*   **Input Data:** `clean_data/analysis_ready.csv` (สร้างจาก Step 0)
*   **Output Data:**
    *   `results/impulse_response_overall.csv` — IRF โดยรวม
    *   `results/irf_<commodity>.csv` — IRF แยกตาม Commodity (4 ไฟล์)
    *   `results/post_promo_dip_analysis.csv` — วิเคราะห์ Post-Promo Dip
    *   `results/promo_spacing_effectiveness.csv` — ระยะห่างโปรฯ กับ Lift
    *   `results/cannibalization_summary.csv` — Cannibalization Check
    *   `results/promo_decay_summary.json` — สรุปผลรวม
*   **Charts:**
    *   `charts/step2_promo_decay/01_impulse_response_overall.png`
    *   `charts/step2_promo_decay/02_irf_by_commodity.png`
    *   `charts/step2_promo_decay/03_promo_spacing_effectiveness.png`
    *   `charts/step2_promo_decay/04_category_cannibalization.png`

## 2. Executive Summary
Step 2 ตอบคำถามสำคัญที่ Step 1 ยังไม่ได้ไข: **"กำไรที่ได้จากโปรโมชั่นวันนี้ จะถูก 'คืน' ในสัปดาห์หน้าหรือไม่?"**

เราใช้ **Event Study Design** กับ **Impulse Response Function** เพื่อติดตามผลกระทบของโปรโมชั่นตั้งแต่ 4 สัปดาห์ก่อน จนถึง 4 สัปดาห์หลังงาน พร้อมวิเคราะห์ **Post-Promo Dip** (ปรากฏการณ์ "ซื้อตุน") และ **Optimal Promo Spacing** (ความถี่ที่เหมาะสม)

**ผลลัพธ์หลัก (จริง):**
*   โปรโมชั่นเพิ่มยอดขาย **+15.06%** ในสัปดาห์โปรฯ (t=0)
*   หลังโปรฯ ยอดตกต่ำสุดเพียง **-0.72%** (Post-Promo Dip ต่ำ)
*   ผลสะสมสุทธิ (Net Cumulative) = **+16.75%** → ยอดขายส่วนเพิ่มเป็น "ของจริง" ไม่ใช่แค่ดึงยอดอนาคตมา

## 3. Problem Statement
Step 1 บอกว่าโปรโมชั่นสร้าง Lift ได้ แต่ยังมีคำถามค้างคา:
1.  **Forward Buying:** ลูกค้าแค่ "ซื้อตุน" ช่วงลดราคา แล้วหยุดซื้อหลังโปรฯ ใช่หรือไม่?
2.  **Decay Pattern:** ผลโปรโมชั่นจะ "หมดฤทธิ์" เร็วแค่ไหน?
3.  **Optimal Frequency:** ทำโปรโมชั่นบ่อยแค่ไหนถึงจะได้ผลดีที่สุด? ทำถี่เกินไปจะทำให้ลูกค้าชินหรือไม่?
4.  **Category Cannibalization:** การโปรฯ สินค้าตัวหนึ่ง จะดึงยอดขายจากสินค้าตัวอื่นในหมวดเดียวกันมั้ย?

## 4. Methodology & Logical Reasoning

### 4.1 Data Preparation (Panel Aggregation)
*   ใช้ข้อมูลเดียวกับ Step 1 — Aggregate เป็น **Store-Week-UPC-Commodity** Panel
*   สร้าง `has_any_promo` flag (Feature หรือ Display หรือ Coupon)
*   ใช้ `log1p()` แทน `log()` เพื่อรองรับค่า 0 (หลัง clip negative sales)
*   **Handling Negatives:** Clip `dollar_sales` และ `units` ที่ < 0 เป็น 0 (Returns)

### 4.2 Identifying Promo Events (Isolated Events)
**กลยุทธ์: หา "Isolated" Promo Events** — สัปดาห์ที่มีโปรฯ โดยรอบข้างสะอาด

*   สำหรับแต่ละคู่ Store-UPC ที่มีข้อมูลอย่างน้อย 9 สัปดาห์ (2×EVENT_WINDOW+1)
*   เงื่อนไข: สัปดาห์โปรฯ ต้องมี **≥2 สัปดาห์สะอาดก่อน** และ **≥2 สัปดาห์สะอาดหลัง**
*   **Reasoning:** ถ้าโปรฯ ซ้อนกัน ผลจะปนเปื้อน (Contamination) ทำให้แยกไม่ออกว่า Dip เกิดจากอะไร

**ผลลัพธ์จริง:**
*   พบ **56,688 Isolated Events** จากทั้งหมด
*   มีการตรวจ Coverage (%) เพื่อเช็ค Bias — ถ้า < 50% จะมี Warning

### 4.3 Event Study Model (Impulse Response Function)
**โมเดลหลัก:**
```
log(sales) ~ Σ β_t × 1(relative_t = t) + Event FE + ε
```

*   **Relative Time Indicators:** สร้าง Dummy variables สำหรับ t = -4 ถึง t = +4 (9 สัปดาห์)
*   **Reference Period:** t = -4 (สัปดาห์ที่ไกลที่สุดก่อนโปรฯ) — ค่า Effect = 0 เป็น Baseline
*   **Event Fixed Effects:** ใช้ Within-Transformation (หัก mean ของแต่ละ Event ออก)
*   **Clustered Standard Errors:** Cluster ที่ระดับ Store-UPC เพื่อรองรับ Autocorrelation ภายใน Store-Product
*   แปลง Coefficient → % Effect ด้วย: `(exp(β) - 1) × 100`

### 4.4 Commodity-Level IRF
*   รันโมเดลเดียวกันแยกสำหรับ 4 Commodities: Pasta, Pasta Sauce, Pancake Mixes, Syrups
*   ข้าม Commodity ที่มี observations < 200

**ผลลัพธ์จริงตาม Commodity:**

| Commodity | Promo Lift (t=0) | Worst Dip | Net Cumulative | Gross→Net |
|-----------|-----------------|-----------|----------------|-----------|
| Pasta Sauce | **+21.00%** | -1.46% | +20.89% | **99%** |
| Pasta | +8.96% | +0.51% | +14.92% | **166%** |
| Syrups | +6.12% | -0.57% | +8.13% | **133%** |
| Pancake Mixes | +3.32% | -5.71% | -17.24% | **-520%** |

### 4.5 Post-Promo Dip Analysis
*   คำนวณ **Dip Magnitude** = ค่า Effect ที่ต่ำที่สุดหลังโปรฯ (t+1 ถึง t+4)
*   **Recovery Week** = สัปดาห์แรกที่ Effect กลับมาอยู่ภายใน ±0.5% ของ Baseline
*   **Gross→Net Ratio** = `(Promo Lift + ΣPost Effects) / Promo Lift × 100`
    *   > 80% → 🟢 Genuine Demand (Cannibalization ต่ำ)
    *   50–80% → 🟡 Moderate Forward-Buying
    *   < 50% → 🔴 High Forward-Buying

### 4.6 Optimal Promo Spacing Analysis
*   วัดระยะห่างเฉลี่ย (Gap) ระหว่างโปรฯ ของแต่ละ Store-UPC
*   แบ่ง Bin: 1-2w, 3-4w, 5-6w, 7-8w, 9-12w, 13+w
*   คำนวณ Average Raw Lift ในแต่ละ Bin → หา Bin ที่ Lift สูงสุด = **Optimal Spacing**
*   **Statistical Validation:** ใช้ OLS Regression ควบคุม Commodity `Lift ~ C(gap_bin) + C(commodity)` — Robust SE (HC1)

### 4.7 Cannibalization Analysis (Category vs Item Lift)
*   **Level:** Aggregate ขึ้นเป็น Category-Store-Week
*   **Model:** `log_cat_sales ~ is_promo_any_item` + Store FE + Week FE (ผ่าน Demeaning)
*   **ตัวชี้วัด:** เปรียบเทียบ Item Lift (จาก IRF t=0) กับ Category Lift:
    *   Category Lift ≥ Item Lift → **Growth (Halo Effect)** — โปรฯ ช่วย Category ทั้งหมด
    *   Category Lift < Item Lift → **Cannibalization** — โปรฯ ดึงยอดจากสินค้าอื่น

**ผลลัพธ์จริง:**

| Commodity | Item Lift | Category Lift | Cannib Rate | Status |
|-----------|----------|--------------|-------------|--------|
| Pancake Mixes | 3.32% | 15.85% | -378% | 🟢 Growth (Halo) |
| Syrups | 6.12% | 9.26% | -51% | 🟢 Growth (Halo) |
| Pasta | 8.96% | 5.11% | 43% | 🔴 Cannibalization |
| Pasta Sauce | 21.00% | 6.37% | 70% | 🔴 Cannibalization |

*   **Insight:** Pasta Sauce มี Item Lift สูง +21% แต่ Category Lift แค่ +6.37% → 70% ของยอดมาจากการดึงยอดสินค้าอื่นในหมวดเดียวกัน

## 5. Technical Insights & Findings (สรุปรวม)
1.  **Post-Promo Dip มีจริง แต่เล็กน้อยโดยรวม:** Worst dip -0.72% → โปรฯ ส่วนใหญ่สร้าง Genuine Demand
2.  **Commodity แตกต่างกันมาก:** Pancake Mixes มี Gross→Net -520% (Forward-Buying หนัก) แต่ Pasta Sauce แทบจะ 99% Net Retention
3.  **Cannibalization เป็น Mix:** Pasta Sauce มี Item Lift สูงแต่ Cannib Rate 70% ขณะที่ Pancake Mixes กลับมี Halo Effect ช่วย Category ทั้งหมด
4.  **ระยะห่างโปรฯ มีผลจริง:** โปรฯ ที่ถี่เกินไป (1-2w) ให้ Lift ต่ำกว่าโปรฯ ที่เว้นช่วง

## 6. Key Knowledge Applied
*   **Causal Inference:** Event Study Design, Impulse Response Function
*   **Econometrics:** Within-Transformation, Clustered Standard Errors (Store-UPC level)
*   **Marketing Science:** Forward-Buying Theory, Post-Promo Dip, Cannibalization Assessment
*   **Statistical Methods:** Categorical Regression สำหรับ Spacing Validation, Robust SE (HC1)

## 7. Challenges & Solutions
| ความท้าทาย | วิธีแก้ |
|------------|---------|
| โปรฯ ซ้อนกันทำให้วัด Effect ยาก | กรองเฉพาะ Isolated Events (≥2 สัปดาห์สะอาดทั้ง 2 ฝั่ง) |
| Events มากเกินไป ทำให้คำนวณช้า | Sample สูงสุด 50,000 events |
| Negative Sales (Returns) ทำให้ log พัง | Clip ค่าลบเป็น 0 + ใช้ `log1p()` |
| Cannibalization วัดยาก | เปรียบเทียบ Item Lift กับ Category Lift แยก |
| ไม่แน่ใจว่า Spacing มีผลจริงหรือแค่ Commodity Mix | ใช้ Regression ควบคุม `C(commodity)` ยืนยัน |

## 8. Detailed Action Plan
1.  **Review IRF Charts:** ดู `01_impulse_response_overall.png` → ภาพรวม Lift + Dip
2.  **Commodity Breakdown:** ดู `02_irf_by_commodity.png` → ระบุ Commodity ที่ Dip หนัก
3.  **Spacing Strategy:** ดู `03_promo_spacing_effectiveness.png` → กำหนดความถี่โปรฯ ที่เหมาะสม
4.  **Cannibalization Check:** ดู `04_category_cannibalization.png` → ระวัง Pasta Sauce (Cannib 70%)
5.  **Apply Calendar:** ใช้ Optimal Spacing per Commodity จากผลวิเคราะห์เพื่อวางแผนปฏิทินโปรฯ
6.  **Combine Step 1 + 2:** รวมข้อมูล "ทำกำไรเท่าไหร่" (Step 1) กับ "ทำบ่อยแค่ไหน" (Step 2) → สร้าง Executive Summary

---
