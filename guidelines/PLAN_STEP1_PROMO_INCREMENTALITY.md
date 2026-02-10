# 📋 Project Plan: Step 1 — Promo Incrementality Analysis (Day 1)

**วันที่:** 2026-02-10
**ไฟล์:** `step1_promo_incrementality.py`
**ระยะเวลา:** ~8-10 ชั่วโมง
**Prerequisites:** Step 0 ต้องรันเสร็จก่อน (ต้องมี `output/clean_data/analysis_ready.csv`)

---

## 🎯 เป้าหมาย
วัด **Causal Effect** ของ Promotion แต่ละประเภท (Feature/Display/Coupon) ต่อยอดขาย  
ตอบคำถาม: "โปรโมชันไหนทำให้ยอดเพิ่ม **จริง** vs ลูกค้าจะซื้ออยู่แล้ว?"

## 🧠 Methodology

### Fixed Effects Panel Regression
```
log(sales) ~ β₁·Feature + β₂·Display + β₃·Coupon + αᵢ(store_FE) + γₜ(week_FE)
```
- **Store Fixed Effects (αᵢ):** ควบคุมความแตกต่างระหว่างสาขา (ทำเล, ขนาด, ฯลฯ)
- **Week Fixed Effects (γₜ):** ควบคุม seasonality และ macro trends
- **Within-transformation:** ใช้แทน dummy variables เพื่อประสิทธิภาพกับ 5M+ rows
- **Robust SE (HC1):** แก้ heteroskedasticity

### การตีความ
- Coefficient = log-point change → แปลงเป็น % ด้วย `(e^β - 1) × 100`
- เช่น β = 0.15 → `(e^0.15 - 1) × 100 = +16.2%` sales lift

## 📊 Sections ในสคริปต์ (10 Sections)

### Section 1: Load Data
- โหลด `analysis_ready.csv` จาก Step 0

### Section 2: Aggregate to Store-Week-UPC Panel
- Aggregate จาก transaction-level เป็น store-week-upc level
- สร้าง `log_sales`, `log_units`, `unit_price`, `gross_profit`
- ป้องกันการนับซ้ำ

### Section 3: Descriptive Analysis (Before Causal)
- เปรียบเทียบ raw average sales: promo vs no-promo
- **⚠️ หมายเหตุ:** ตัวเลขนี้เป็น correlational ยังไม่ใช่ causal
- 📈 Chart: `01_raw_lift_by_promo_type.png`

### Section 4: Fixed Effects Regression (Model 1)
- Within-transformation (demean by store + week)
- OLS regression with HC1 robust standard errors
- สรุป causal effects เป็น % lift

### Section 5: Interaction Effects (Model 2)
- Feature × Display, Feature × Coupon, Display × Coupon
- ตรวจว่า promo ทำงานร่วมกัน (synergy) หรือลดทอน (diminishing)

### Section 6: Effects by Commodity
- แยกวิเคราะห์ทั้ง 4 commodity (pasta, pasta sauce, pancake mixes, syrups)
- หาว่า commodity ไหนตอบสนอง promo ดีที่สุด
- 📈 Charts: `02_commodity_promo_heatmap.png`, `03_commodity_promo_bars.png`

### Section 7: Robustness Tests
| Test | วิธีการ | เกณฑ์ผ่าน |
|------|---------|----------|
| **Placebo** | สุ่มสลับ treatment labels → effect ควรเป็น 0 | p > 0.05 |
| **Pre-Trend** | แบ่ง early/late period → effect ควรคงที่ | coefficients ใกล้กัน |
| **Sensitivity** | เปลี่ยน margin assumption (15-40%) | ทิศทางไม่เปลี่ยน |

- 📈 Chart: `05_robustness_real_vs_placebo.png`

### Section 8: Promo Leaderboard & Recommendations
- จัดอันดับ promo ตาม incremental profit
- Commodity-level leaderboard (Top opportunities)
- Budget Reallocation Playbook

### Section 9-10: Visualizations & Export
- 📈 Chart: `04_causal_effects_summary.png`
- CSV: `promo_leaderboard.csv`, `commodity_promo_effects.csv`
- JSON: `model_summary.json`
- CSV: `sensitivity_analysis.csv`

## 📦 Output ที่ได้

### Charts (5 ไฟล์)
```
output/charts/step1_promo_incrementality/
├── 01_raw_lift_by_promo_type.png
├── 02_commodity_promo_heatmap.png
├── 03_commodity_promo_bars.png
├── 04_causal_effects_summary.png
└── 05_robustness_real_vs_placebo.png
```

### Results (4 ไฟล์)
```
output/results/
├── promo_leaderboard.csv          — อันดับ promo ตาม incremental profit
├── commodity_promo_effects.csv    — effect แยกตาม commodity
├── model_summary.json             — สรุป model parameters
└── sensitivity_analysis.csv       — sensitivity ต่อ margin
```

## 📏 Metrics ที่รายงาน
- **Causal Sales Lift (%)** — % เพิ่มจาก promo (causal, ไม่ใช่ raw)
- **Incremental Sales ($/occasion)** — ยอดขายส่วนเพิ่มต่อครั้ง
- **Incremental Profit ($/occasion)** — กำไรส่วนเพิ่มต่อครั้ง (margin 30%)
- **Total Incremental Profit ($)** — รวมทั้งหมดจากทุก occasion
- **Statistical Significance** — p-value < 0.05

## ⚠️ Assumptions & Limitations
1. **Margin 30%** — สมมติ, ทำ sensitivity 15-40%
2. **Coupon = used, ไม่ใช่ offered** — มี selection bias (คนที่ใช้ coupon อาจเป็น deal-seeker)
3. **Feature/Display = offered at store-week level** — ดีกว่า coupon ในแง่ identification
4. **No price data** — ใช้ unit_price proxy (dollar_sales / units)

## 🏃 วิธีรัน
```bash
# ต้องรัน Step 0 ก่อน (ถ้ายังไม่ได้รัน)
.\.venv\Scripts\python.exe step0_data_cleaning.py

# รัน Step 1
.\.venv\Scripts\python.exe step1_promo_incrementality.py
```
