# 🛡️ Full Project Audit Report
**วันที่:** 2026-02-12  
**ผู้ตรวจ:** Senior Data Governance & Strategy Auditor + Principal Causal Inference Expert  
**ขอบเขต:** ทุก Script ใน Pipeline (Step 0-3, 2b, 3b, Comparisons, Baseline Audit)

---

## 📊 Overall Score & Status

| โปรเจค | Status | Confidence |
|--------|--------|------------|
| Step 0: Data Cleaning | ⚠️ Action Required | Medium |
| Step 1: Promo Incrementality | ⚠️ Action Required | Medium-High |
| Step 2: Promo Decay & Cannibalization | ⚠️ Action Required | Medium |
| Step 2b: Display Decay | ⚠️ Action Required | Medium |
| Step 3: Profitability | ⚠️ Action Required | Medium |
| Step 3b: Display Profitability | ⚠️ Action Required | Medium |
| Comparison Scripts (2vs2b, 3vs3b) | ✅ Approved | High |
| Baseline Audit | ✅ Approved | High |

---

## 🔍 Detailed Audit by Project

---

### Step 0: Data Cleaning (`step0_data_cleaning.py`)

#### 📑 Data Analysis Audit Report

**1. Summary of Claim:**  
สร้าง analysis-ready dataset จาก raw data 4 ตาราง พร้อม Fixed Unit Cost model

**2. 🚨 Critical Red Flags:**
- **Product Size Cleaning ถูกตัดออก (L96-98):** Comment `# ... (Insert full size cleaning logic here if needed)` — product_size cleaning logic ถูก abbreviated ทำให้ outlier product sizes อาจหลุดเข้า analysis ได้
- **Assumed Margins (L31-36):** Margin 30-40% เป็น hardcoded "Industry Benchmarks" ไม่ได้มาจากข้อมูลจริง — ทุก downstream calculation (unit_cost, gross_profit_true) ขึ้นอยู่กับสมมติฐานนี้

**3. ⚠️ Methodological Concerns:**
- **Regular Price = 95th Percentile (L153):** ดีกว่า mean/median แต่อาจ overestimate สำหรับสินค้าที่ราคาเปลี่ยนบ่อย (Price Skew) ทำให้ unit_cost สูงเกินจริง → profit ต่ำเกินจริง
- **Fallback for Missing Regular Price (L160):** ใช้ `unit_price` ซึ่งอาจเป็นราคา promo → unit_cost จะต่ำเกินจริง → profit สูงเกินจริง (ย้อนแย้งกับ 95th pctl)
- **Private Label Bonus +10% (L38):** ไม่ validated จากข้อมูลจริง

**4. 🛡️ Verification & Robustness Check:**
- ❌ ไม่มี Data Distribution Check หลัง cleaning (histogram, boxplot)
- ✅ มี Negative Profit Check (L174-177)
- ❌ ไม่มี Unit Test / Data Quality Test สำหรับ pipeline

**5. ✅ Refined Conclusion:**  
Pipeline ทำงานได้ถูกต้องตาม logic ที่ออกแบบ แต่ **margin assumption เป็น single biggest risk** ที่ส่งผลกระทบต่อทุก downstream analysis — ควรหาวิธี validate หรืออย่างน้อยทำ sensitivity analysis ที่ margin ±5%

---

### Step 1: Promo Incrementality (`step1_promo_incrementality.py`)

#### 📑 Causal Inference Audit Report

**1. Summary of Claim:**  
Promo types (Feature, Display, Coupon) มี causal effect ต่อ Sales Lift — วัดได้จาก Fixed Effects regression

**2. 🚨 Critical Red Flags:**
- **Two-Way FE Demeaning ไม่สมบูรณ์ (L96-101):** ใช้ Store FE + Week FE แยกกัน (Additive Demeaning) แทน Store×Week หรือ Store-UPC pair FE → ไม่ได้ control Store-Specific Time Trends ที่อาจ confound treatment — อาจทำให้ lift estimates มี upward bias ถ้า stores ที่ทำ promo เป็น stores ที่มี trend ดีอยู่แล้ว
- **ไม่มี UPC Fixed Effects:** Demeaning ทำ Store + Week แต่ไม่ได้ทำ UPC level → UPC-level unobserved heterogeneity ยังอยู่

**3. ⚠️ Methodological Concerns:**
- **Profit Calculation Logic (L218-223):** ถ้า lift ≤ 0 ให้ `incr_sales = 0` แทนที่จะคำนวณ negative incremental — ทำให้ negative-ROI tactics ถูกตัดออก ไม่แสดงใน leaderboard → **Survivorship bias ใน leaderboard**
- **Sensitivity Analysis มี Dead Code (L429-448):** Loop ที่ L429-448 มี `pass` statements ไม่ทำอะไร — sensitivity analysis ที่ใช้จริง (L450-486) ทำเฉพาะ Top 3 tactics เท่านั้น
- **No Multiple Testing Correction:** P-values ไม่ได้ adjust (Bonferroni/FDR) ทั้งที่ model มีหลายตัวแปร
- **Interaction Profit Calc ซ้ำ logic (L268-309):** Copy-paste จาก single-effect profit calc → DRY violation

**4. 🛡️ Verification & Robustness Check:**
- ✅ Placebo Test (L386-404) — ดีมาก เป็น Gold Standard
- ✅ Sensitivity Analysis (L450-486) — ดี แต่ทำเฉพาะ Top 3
- ❌ ไม่มี Pre-Trend Test (Parallel Trends assumption)

**5. ✅ Refined Conclusion:**  
Model ใช้ได้ดีเป็น **Associational Analysis with Store+Week controls** แต่ **ไม่ควร claim "causal effect" อย่างเต็มที่** เพราะไม่ได้ control Time-Varying Confounders (เช่น competitor actions, seasonality × store interaction) — ควรเปลี่ยนคำจาก "causal lift" เป็น "conditional association controlling for store and time fixed effects"

---

### Step 2: Promo Decay & Cannibalization

#### 📑 Causal Inference Audit Report

**`step2_promo_decay_cannibalization.py`**

**1. Summary of Claim:**  
วัด 4 สิ่ง: (1) Promo decay ยาวกี่สัปดาห์ (2) Post-promo dip (3) Cannibalization (4) Optimal spacing

**2. 🚨 Critical Red Flags:**
- **Lag Direction (L103):** `panel_sorted.groupby().shift(lag)` — shift(0) = current, shift(1) = LAG 1 (week before) ไม่ใช่ "1 week after" — **ชื่อตัวแปร `promo_lag_0` ถึง `promo_lag_4` ทำให้สับสน** ถ้าตั้งใจจะวัด decay (effect after promo ends) ต้องใช้ shift(-1) สำหรับ lead ไม่ใช่ shift(1) สำหรับ lag
  - **อย่างไรก็ตาม:** เมื่อใส่ทุก lag เข้า regression พร้อมกัน (L132-134) ผล coefficient ของแต่ละ lag ยังถูกต้อง เพราะ model คือ Distributed Lag Model — เฉพาะ **interpretation ที่ต้องระวัง**: `promo_lag_1` หมายถึง "ผลของ promo ที่เกิดขึ้น 1 สัปดาห์ก่อน" ไม่ใช่ "ผล 1 สัปดาห์หลัง promo"

**3. ⚠️ Methodological Concerns:**
- **Cannibalization Rate Formula (L250):** `cannibal_rate = (item_lift - cat_lift) / item_lift` — สมมติให้ difference ระหว่าง item lift กับ category lift เป็น cannibalization ทั้งหมด → ไม่ account สำหรับ complementary purchases (cross-selling) หรือ new customer acquisition
- **Spacing Analysis ไม่มี Baseline Control (L316):** เปรียบเทียบ mean sales ของ promo occasions ตาม gap bin โดยไม่ control for product, store, or seasonality → **Simpson's Paradox risk** — สินค้า premium อาจ promo ห่างกว่า → sales/occasion สูงกว่า ไม่ใช่เพราะ gap ดี
- **Demean ใช้ Store เดียว (L117-118):** Step 2 ใช้ Store FE อย่างเดียว ไม่มี UPC FE → inconsistent กับ Step 1 ที่ใช้ Store+Week

**4. ✅ Refined Conclusion:**  
IRF analysis เป็น directionally correct แต่ **interpretation ต้องระวังเรื่อง lag direction** และ **cannibalization rate เป็น upper-bound estimate** เพราะไม่ได้ exclude cross-selling effects

---

**`step2b_promo_decay_display.py`**

**⚠️ Additional Concerns:**
- **"Display Only" ≠ "Display Causal Effect":** Script กรอง `has_display == 1` แต่ไม่ได้ exclude weeks ที่มี Feature/Coupon ด้วย → ถ้า display มักมาพร้อม feature → confounded
- **Event Study Design (L90-121):** "Isolated Display Events" criteria ดี — ต้องไม่มี promo ก่อน/หลัง → ลด confounding จาก adjacent promotions
- **Sample Size อาจจำกัด:** Isolated events ที่ pass criteria อาจน้อยมาก → wide CI → ไม่ reliable

---

### Step 3: Profitability (`step3_profitability_optimization.py`)

#### 📑 Data Analysis Audit Report

**1. Summary of Claim:**  
คำนวณ Net Profit Impact ของ promo per commodity ผ่าน Waterfall (Volume + Price + Cannibalization) → ROI → BCG Matrix

**2. 🚨 Critical Red Flags:**
- **debug_step3.log Hardcoded (L33):** Script เปิด `debug_step3.log` ทุกครั้งที่รัน — ควรลบหรือทำ optional
- **Chain of Assumptions ยาว:** Profit = f(Margin From Step 0) × f(Lift From Step 1) × f(Cannibalization From Step 2) — Error propagation ไม่ได้ถูก quantify → ถ้า assumptions ใน Step 0 ผิด 5% ผลรวมอาจเปลี่ยน direction ได้

**3. ⚠️ Methodological Concerns:**
- **ROI Capping (L252-258):** ถ้า investment < $1 → ROI cap ที่ ±999% — สำหรับ Display promos ที่ไม่มี markdown, investment ≈ 0 → ROI ไม่มีความหมาย ควรใช้ metric อื่น (เช่น Profit per Display Week)
- **Mann-Whitney U at Aggregate Level (L199-206):** Test ที่ aggregate weekly level (mean weekly sales per commodity) → sample size เล็กกว่า actual transactions มาก → power ต่ำ → ไม่ detect effect ที่จริงๆ มีอยู่ (Type II error risk)
- **Simple Lift Fallback (L192):** `max(0, simple_lift_pct)` — cap ที่ 0 ทำให้ commodities ที่ promo ทำให้ sales ตกจริง ถูกรายงานเป็น "no effect" แทน "negative effect"
- **BCG Threshold ใช้ Median (L358):** ดีกว่า hardcoded 20% แต่ถ้ามีแค่ 4 commodities → median ไม่ค่อยมีความหมาย

**4. 🛡️ Verification & Robustness Check:**
- ❌ ไม่มี Sensitivity Analysis สำหรับ margin assumptions
- ❌ ไม่มี Bootstrap CI สำหรับ Net Profit Impact
- ✅ Mann-Whitney U Test (L199-206) — ดี แต่ sample อาจเล็กเกินไป

**5. ✅ Refined Conclusion:**  
Profitability analysis เป็น **directionally useful** สำหรับ strategic recommendations แต่ **ตัวเลข absolute ไม่ควรถือเป็น ground truth** เพราะ chain of assumptions ยาวและไม่ได้ QuantifyUncertainty — ควรนำเสนอเป็น "estimated range" ไม่ใช่ "exact number"

---

**`step3b_profitability_display.py`**

**⚠️ Additional Concerns:**
- **Confounders ใน Pure Display (L109-141):** "Pure Display = Display ON, NO Feature/Coupon" → ดี ลด confounding ได้บ้าง แต่ยังไม่ได้ control: store traffic, competitor actions, day-of-week effects
- **ไม่ได้ใช้ Step 1 Model Lift สำหรับ Display-Specific:** ใช้ Simple Average Lift → ไม่ได้ benefit จาก causal modeling ของ Step 1

---

### Comparison Scripts (2vs2b, 3vs3b)

#### 📑 Data Analysis Audit Report

**Status: ✅ Approved**

**Concerns (Minor):**
- `step3_vs_3b`: Chart `02_efficiency_shift.png` ซ้ำกับ `03_efficiency_shift.png` (version เก่า)
- เปรียบเทียบ "All Promo" vs "Display Only" — population ต่างกัน → ไม่ใช่ apple-to-apple comparison แต่ script document ชัดเจนว่าเป็น "scenario comparison" ไม่ใช่ A/B test
- Executive Summary Table design ดี, ใช้งานได้จริง

---

### Baseline Audit (`step_baseline_audit.py`)

#### 📑 Data Analysis Audit Report

**Status: ✅ Approved**

**Strengths:**
- ครอบคลุม Business KPI, Grain Sanity, DQ Dimensions, Time/Geography, Retail Checks
- ใช้ `dq_test_pack.py` เป็น utility library ดี
- Export ทั้ง JSON, Markdown Scorecard, Risk Log

**Minor Note:**
- `dq_test_pack.py` ไม่มี unit test — แต่ functions เรียบง่ายพอที่จะ visually verify ได้

---

## 💼 Business Review (ภาพรวม)

**Requirement Fit:** ✅ ดี — Pipeline ตอบโจทย์ "Promo Effectiveness Deep Dive" ครบ value chain (Data → Causal → Profitability → Strategy)

**Insight Quality:**
- ⚠️ "So What?" มีบาง — Strategic Recommendations (BCG Matrix) actionable ดี
- ⚠️ แต่ Uncertainty ไม่ได้สื่อสาร → ผู้ใช้อาจเข้าใจผิดว่าตัวเลขเป็น "definitive"

**Blind Spots:**
1. **ไม่มี Competitor Data:** ไม่สามารถแยกได้ว่า sales lift เป็นเพราะ promo หรือ competitor ถอน promo
2. **ไม่มี Customer-Level Analysis:** ไม่รู้ว่า promo ดึงลูกค้าใหม่ หรือแค่ shift timing ของลูกค้าเดิม (Forward Buying)
3. **Time Period Dependency:** ผลอาจเปลี่ยนตาม season/year — ไม่มี temporal stability test

---

## 💡 Recommendations (Action Items)

### Fix Immediately (ต้องแก้ก่อนนำเสนอ)
1. ~~**Step 3:** ลบ `debug_step3.log` file creation (L33)~~ → จะลบไฟล์ debug ใน cleanup phase
2. **Step 1:** แก้ profit calc ให้แสดง negative lift ด้วย (L218-220) ไม่ใช่ cap ที่ 0

### Optimization (ทำแล้วงานดีขึ้น)
1. **Step 0:** เพิ่ม Margin Sensitivity Analysis ± 5% ที่ Step 0 level
2. **Step 1:** เพิ่ม UPC FE ใน demeaning (Store + Week + UPC)
3. **Step 2:** แก้ชื่อตัวแปร `promo_lag_X` เป็น `promo_t_minus_X` เพื่อลดความสับสน
4. **Step 3:** เปลี่ยนจาก ROI cap 999% เป็น "Profit per Display Week" metric สำหรับ zero-investment cases
5. **ทุก Step:** เพิ่ม `warnings.filterwarnings('default')` ใน development mode

---

## 🗑️ Cleanup Actions Taken
ดูรายละเอียดในหัวข้อ "ไฟล์ที่ลบ" ด้านล่าง
