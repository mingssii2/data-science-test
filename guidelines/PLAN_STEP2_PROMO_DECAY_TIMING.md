# 📋 Project Plan: Step 2 — Promo Decay & Timing Optimizer (Day 2)

**วันที่:** 2026-02-10
**ไฟล์:** `step2_promo_decay_timing.py`
**ระยะเวลา:** ~6-8 ชั่วโมง
**Prerequisites:** Step 0 ต้องรันเสร็จก่อน (ต้องมี `output/clean_data/analysis_ready.csv`)

---

## 🎯 เป้าหมาย
วัดว่า promo มีผลกี่สัปดาห์, มี **post-promo dip** ไหม, และ **optimal promo spacing** คือเท่าไร  
ตอบคำถาม: "Net incremental จริงๆ เท่าไร หลังหัก dip?" + "ควรลง promo ถี่แค่ไหน?"

## 🧠 Methodology

### Event Study Design
```
log(sales) ~ Σ βₜ × 1(relative_week = t) + event_FE
```
- **Event = promo week** ที่เป็น "isolated" (สัปดาห์รอบข้างไม่มี promo)
- **Relative time t ∈ {-4, -3, ..., 0, ..., +3, +4}**
- **Reference period = t-4** (furthest pre-period, dropped)
- **Event Fixed Effects:** ควบคุมความแตกต่างระหว่าง events

### Impulse Response Function (IRF)
- β₀ = promo week effect (t=0) → "Gross Lift"
- β₁, β₂, ... = post-promo effects → "Post-Promo Dip" (ถ้าติดลบ)
- Net = Σ(β₀ + β₁ + β₂ + ...) → "Net Cumulative Effect"

### Optimal Spacing
- วิเคราะห์ความสัมพันธ์ระหว่าง "ระยะห่างระหว่าง promo" กับ "effectiveness"
- แบ่ง bin: 1-2w, 3-4w, 5-6w, 7-8w, 9-12w, 13+w

## 📊 Sections ในสคริปต์ (9 Sections)

### Section 1: Load & Prepare Panel
- โหลด analysis_ready.csv
- Aggregate เป็น store-week-upc panel

### Section 2: Identify Isolated Promo Events
- สแกนหา promo weeks ที่มีสัปดาห์รอบข้างไม่มี promo
- เกณฑ์: อย่างน้อย 2 clean pre-weeks + 2 clean post-weeks
- ป้องกัน contamination จาก overlapping promos

### Section 3: Build Event Study Panel
- สร้าง relative time indicators (t-4 ถึง t+4) สำหรับแต่ละ event
- จับคู่ actual sales data กับ relative time position
- Sample ไม่เกิน 50,000 events ถ้ามีมากเกินไป (เพื่อ performance)

### Section 4: Impulse Response Function (Overall)
- Within-transformation ด้วย event fixed effects
- OLS regression → βₜ coefficients
- แปลงเป็น % effect per relative week
- คำนวณ: promo lift, worst dip, net cumulative, gross→net ratio

### Section 5: IRF by Commodity
- แยก estimate IRF ทั้ง 4 commodity
- เปรียบเทียบ decay pattern: commodity ไหน dip เยอะ/น้อย
- 📈 Chart: `02_irf_by_commodity.png` (2×2 subplot)

### Section 6: Post-Promo Dip Deep Dive
- วัด dip magnitude per commodity
- หา recovery week (กลับมา baseline)
- คำนวณ Gross→Net Ratio:
  - **>80%** → 🟢 Low cannibalization — genuine demand
  - **50-80%** → 🟡 Moderate forward-buying
  - **<50%** → 🔴 High forward-buying — promo shifts timing only

### Section 7: Optimal Promo Spacing
- วิเคราะห์ avg gap between promos vs raw lift effectiveness
- แยกตาม commodity
- หา optimal gap (weeks) per commodity
- 📈 Chart: `03_promo_spacing_effectiveness.png`

### Section 8: Promo Calendar Recommendations
- สรุป recommendation per commodity:
  - Promo lift magnitude
  - Post-promo dip severity
  - Net retention ratio
  - Optimal spacing
  - Action recommendation

### Section 9: Export Results
- CSV/JSON exports ทั้งหมด

### Section 10: Cannibalization Analysis (New Request)
- **Objective:** Verify if promo sales are just stealing from other products in the same category.
- **Method:**
    - Aggregate sales to `Category-Store-Week` level.
    - Run Regression: `Log(Category Sales) ~ Has_Strong_Promo_Any_Item + Store_FE + Week_FE`.
    - *Logic:*
        - If Category Lift ≈ Item Lift -> **True Growth (New Demand)**
        - If Category Lift < Item Lift -> **Cannibalization (Stealing Share)**
    - Calculate **"Cannibalization Rate"** (%) = (Item Lift - Category Lift) / Item Lift
- **Output:**
    - `04_category_cannibalization.png`: Bar chart comparing Item Lift vs Category Lift.
    - `cannibalization_summary.csv`: Summary table per category.

## 📦 Output ที่ได้

### Charts (3 ไฟล์)
```
output/charts/step2_promo_decay/
├── 01_impulse_response_overall.png    — IRF curve พร้อม CI
├── 02_irf_by_commodity.png            — IRF แยก 4 commodity
└── 03_promo_spacing_effectiveness.png — Spacing vs effectiveness
```

### Results (6+ ไฟล์)
```
output/results/
├── impulse_response_overall.csv       — IRF data (overall)
├── irf_pasta.csv                      — IRF per commodity
├── irf_pasta_sauce.csv
├── irf_pancake_mixes.csv
├── irf_syrups.csv
├── post_promo_dip_analysis.csv        — Dip summary table
├── promo_spacing_effectiveness.csv    — Spacing analysis
└── promo_decay_summary.json           — Overall summary
```

## 📏 Metrics ที่รายงาน
- **Promo Lift (%, t=0)** — ผลของ promo ในสัปดาห์ที่ลง
- **Post-Promo Dip (%)** — ยอดที่ลดลงหลัง promo
- **Net Cumulative Effect (%)** — ผลรวมสุทธิ (lift - dip)
- **Gross→Net Ratio** — % ของ lift ที่เป็น "genuine incremental"
- **Recovery Week** — สัปดาห์ที่ยอดกลับมา baseline
- **Optimal Promo Gap (weeks)** — ระยะห่างที่ดีที่สุดระหว่าง promo

## 💡 ทำไมต้องทำ (Business Value)

### P&G/Unilever ลงทุนทำเรื่องนี้เพราะ:
1. **Post-Promo Dip = เงินที่หายไป** — ถ้า promo 20% lift แต่ dip -15% ใน 2 สัปดาห์ถัดไป → net เหลือแค่ 5%
2. **Forward Buying** — ลูกค้ากักตุนสินค้าตอนลดราคา แล้วไม่ซื้อหลังจากนั้น
3. **Promo Frequency** — ลง promo ถี่เกินไป → ลูกค้าคาดหวังราคาลด → ไม่ซื้อราคาปกติ

### การนำไปใช้:
- **Budget Planning:** คำนวณ ROI ด้วย net effect (ไม่ใช่ gross)
- **Promo Calendar:** กำหนดตาราง promo ตาม optimal spacing per commodity
- **Category Strategy:** ให้สินค้าที่ dip น้อยลง promo ถี่กว่า

## ⚠️ Assumptions & Limitations
1. **"Isolated" events** — อาจไม่ครอบคลุม promo ทั้งหมด (ตัด overlapping ออก)
2. **Store-UPC level** — ไม่ใช่ household level (ดู aggregate behavior)
3. **No promo cost data** — ใช้ margin proxy
4. **Raw lift for spacing** — Spacing analysis ยังเป็น correlational

## 🏃 วิธีรัน
```bash
# ต้องรัน Step 0 ก่อน (ถ้ายังไม่ได้รัน)
.\.venv\Scripts\python.exe step0_data_cleaning.py

# รัน Step 2
.\.venv\Scripts\python.exe step2_promo_decay_timing.py
```

## 🔗 ความเชื่อมโยงกับ Step 1
| Step 1 ตอบ | Step 2 ต่อยอด |
|-----------|-------------|
| Feature lift = +X% | แต่ net ลงมาเหลือ Y% หลังหัก dip |
| Display ได้ผลดีที่สุด | แต่ dip สูงกว่า Feature → net อาจน้อยกว่า |
| Coupon มี selection bias | Spacing analysis ช่วยดู frequency effect |

**Story รวม:** "Promotion Effectiveness & Optimization Playbook" — จาก gross lift → net lift → optimal calendar
