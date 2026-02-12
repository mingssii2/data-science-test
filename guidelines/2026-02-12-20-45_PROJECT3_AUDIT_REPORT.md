# 🛡️ Project 3 Audit Report: Profitability Analysis & Optimization

**Audit Date:** 2026-02-12  
**Auditor Role:** Senior Data Governance & Strategy Auditor + Principal Causal Inference Expert  
**Scope:** `step3_profitability_optimization.py`, `step3b_profitability_display.py`, `step3_vs_3b_profit_comparison.py`  
**Data Reviewed:** `product_profit_waterfall.csv`, `display_profitability.csv`, `commodity_lift.csv`, `cannibalization_summary.csv`, `strategic_recommendations.csv`

---

## 📊 1. Overall Score & Status

| Dimension | Status | Confidence |
|-----------|--------|------------|
| **Data Science / Statistics** | ⛔ Critical Failure | Low |
| **Data Analytics / Visualization** | ⚠️ Action Required | Medium |
| **Business Analysis** | ⚠️ Action Required | Medium |

**Overall Status: ⛔ Critical Failure** — พบ **Logic Bug ร้ายแรง** ที่ทำให้ผลลัพธ์ Step 3b ทั้งหมดไม่สามารถเชื่อถือได้

---

## 📑 Data Analysis Audit Report (Causal Inference Lens)

### 1. Summary of Claim (สรุปสิ่งที่ Project พยายามสื่อ)

Project 3 พยายามตอบคำถาม:
1. **Step 3:** โปรโมชั่นแต่ละประเภท (All Promo) ให้ Net Profit Impact เท่าไหร่ และ ROI เท่าไหร่
2. **Step 3b:** **Display อย่างเดียว** (ไม่มี Price Cut) ให้กำไรดีกว่า All Promo หรือไม่
3. **Comparison:** ควร Switch จาก All Promo ไปเป็น Display Only หรือไม่

**ข้อเสนอหลัก (Implicit Claim):** "Display drives volume without destroying margin, therefore Display-only is more profitable"

---

### 2. 🚨 Critical Red Flags (จุดอันตรายที่ต้องแก้ทันที)

#### 🚨 RED FLAG #1: `is_pure_display` Condition เป็นไปไม่ได้ (Logic Bug)

> [!CAUTION]
> นี่คือ **Bug ที่ร้ายแรงที่สุด** ทำให้ผลลัพธ์ Step 3b **ทั้งหมดเป็นเท็จ**

**ปัญหา:**
ใน [step0_data_cleaning.py](file:///d:/CPF_Test/data_science/step0_data_cleaning.py#L180-L186):
```python
analysis_df["has_display"] = (analysis_df["display_desc"] != "Not on Display").astype(int)
analysis_df["has_any_promo"] = (
    (analysis_df["has_feature"] == 1) |
    (analysis_df["has_display"] == 1) |  # ← Display included here!
    (analysis_df["coupon"] == 1)
).astype(int)
```

แต่ใน [step3b_profitability_display.py](file:///d:/CPF_Test/data_science/step3b_profitability_display.py#L103-L105):
```python
weekly_df["is_pure_display"] = (
    (weekly_df["is_display_week"] == 1) & (weekly_df["is_promo_week"] == 0)  # ← Impossible!
).astype(int)
```

**เนื่องจาก `has_any_promo` include `has_display` อยู่แล้ว — เมื่อ `is_display_week == 1` ก็จะทำให้ `is_promo_week == 1` เสมอ**  
ดังนั้น `is_pure_display` **จะเป็น 0 ตลอด (empty set)**

**หลักฐาน:** ไฟล์ CSV output ยืนยัน → `Isolation = "All Display (mixed)"` (บรรทัดที่ 126-128 ถูก trigger เพราะ pure display < 10 rows)

**ผลกระทบ:**
- Step 3b **ไม่ได้ isolate Display-only** ตามที่อ้าง แต่ดูข้อมูล **Display ทุกแบบรวม Price Cut**
- การเปรียบเทียบ Step 3 vs 3b **ไม่มีความหมาย** เพราะ treatment group ซ้อนทับกัน
- ข้อเสนอ "Switch to Display" **ไม่มี Evidence รองรับ**

---

#### 🚨 RED FLAG #2: Correlation ถูก Claim เป็น Causation (Step 3)

**ปัญหา:**  
Step 3 คำนวณ Sales Lift จาก **Simple Average (Promo vs Non-promo weeks)** หรือ **Step 1 Model Lift** แล้วใช้ Lift นั้นคำนวณ "Volume Effect" → "Net Profit Impact" → "ROI"

แต่:
- **Step 3 ใช้ `has_any_promo` ซึ่งรวมทุกประเภท** — ไม่สามารถแยก Effect ของ Display vs Feature vs Coupon ได้
- **Simple Lift (fallback)** = `(promo_sales - base_sales) / base_sales` เป็น **Naive Comparison** ที่ไม่ได้ Control ตัวแปรใดๆ
- แม้จะใช้ Step 1 Model Lift ที่มี Fixed Effects แต่ก็ Average หลาย Tactics เข้าด้วยกัน → สูญเสีย Granularity

**Causal Ladder Assessment:** อยู่ที่ระดับ **Association (Seeing)** แต่ถูกนำเสนอราวกับเป็น **Intervention (Doing)**

---

#### 🚨 RED FLAG #3: Cannibalization ถูกใช้ไม่สม่ำเสมอ

**ปัญหา:**  
จาก `cannibalization_summary.csv`:

| Commodity | Cannibalization Rate | Status |
|-----------|---------------------|--------|
| pancake mixes | **-3.78** ← ลบ! | Growth (Halo) |
| pasta | 0.43 | Cannibalization |
| pasta sauce | 0.70 | Cannibalization |
| syrups | **-0.51** ← ลบ! | Growth (Halo) |

ในโค้ด: `cannibal_rate = max(0, cannibal_rate)` — ค่าลบถูก clamp เป็น 0 ✅ ถูกต้อง  
**แต่:** Halo Effect (ค่าลบ) ถูก **ละเลยทั้งหมด** → Profit ของ pancake mixes และ syrups อาจ **ต่ำกว่าความเป็นจริง** เพราะไม่ได้บวก Halo Benefit กลับคืน

**ข้อกังวล:** Rate 69.7% สำหรับ pasta sauce สูงผิดปกติ — ควรตรวจสอบว่าเกิดจาก Selection Bias ในวิธี Compute Cannibalization หรือไม่

---

### 3. ⚠️ Methodological Concerns (ข้อกังวลเชิงเทคนิค)

#### ⚠️ Concern #1: BCG Matrix Thresholds เป็น Arbitrary

```python
if roi > 0 and lift > 20:
    status = "⭐ Star (Hero Item)"
elif roi > 0 and lift <= 20:
    status = "🐄 Cash Cow (Profit Driver)"
```

- **Threshold 20% Lift** ไม่มีที่มา — ไม่ได้ใช้ Percentile, Domain Knowledge, หรือ Statistical Clustering
- ผลลัพธ์ sensitive ต่อ Threshold เดียว: pasta ได้ lift 19.4% → "Cash Cow" แต่ถ้า 20.4% จะกลายเป็น "Star"
- **Recommendation:** ใช้ Median/Quartile ของข้อมูลจริง หรือทำ K-means clustering

#### ⚠️ Concern #2: ROI Semantics ไม่ Consistent

- **Step 3:** `ROI = Net Profit Impact / Markdown Cost` — Investment = **Markdown Cost เท่านั้น** (ไม่รวม Ad Spend, Display Cost, Labor)
- **Step 3b:** ROI ใช้สูตรเดียวกัน **แต่ Display "Pure" ไม่มี Markdown** → Investment ≈ $0 → ROI ถูก Cap ที่ 999%
- **ความจริง:** Display มี Opportunity Cost (shelf space, labor setup, ค่า POP materials) ที่ไม่ถูกรวม
- **ผลกระทบ:** เปรียบเทียบ ROI ระหว่าง Step 3 กับ Step 3b **ไม่ Apple-to-Apple**

#### ⚠️ Concern #3: Statistical Significance ไม่ถูกทดสอบ

- ไม่มี **Confidence Interval** สำหรับ Sales Lift
- ไม่มี **t-test / Mann-Whitney** เปรียบเทียบ Promo Weeks vs Baseline Weeks
- Sample Size ต่างกันมาก: Pasta sauce มี 10,712 display weeks vs 11,021 baseline — ดูสมดุล  
  แต่ Pancake mixes มี 2,349 display weeks vs 31,357 baseline — **imbalanced**
- ไม่รู้ว่า Lift ที่พบ **แตกต่างอย่างมีนัยสำคัญทางสถิติ** หรือไม่

#### ⚠️ Concern #4: Step 3 ดึง Lift จาก Step 1 แบบ Average Across All Tactics

```python
model_lift_map = sig_lift.groupby("Commodity")["Lift %"].mean().to_dict()
```

- Average ของ Lift ทุก Significant Tactics (Display In-Aisle, Feature Back Page, Coupon, etc.) **ถ่วงเท่ากัน**
- ไม่ได้คำนึงถึง **Frequency/Prevalence** ของแต่ละ Tactic
- Syrups มี 16 Significant Tactics ค่า Lift ตั้งแต่ 6.4% ถึง 132% → Average = 31.6% อาจ Misleading

#### ⚠️ Concern #5: Price Elasticity (log_unit_price) ถูกรวมเข้า Lift Average

ใน `commodity_lift.csv`:
```
log_unit_price,0.8421,132.14%,...,syrups
log_unit_price,0.8790,140.87%,...,pancake mixes
```

`log_unit_price` **ไม่ใช่ Promo Tactic** แต่ถูกรวมอยู่ในไฟล์ Lift → เมื่อ Average Lift ใน Step 3 จะ **รวม Price Elasticity effect เข้าไปด้วย** ทำให้ Lift สูงเกินจริง

> [!WARNING]
> ต้อง Filter `log_unit_price` ออกก่อน Average — ถ้าไม่ทำ, Lift ทุก Commodity จะ **สูงเกินจริงประมาณ 3-7%**

#### ⚠️ Concern #6: Data Lineage Fragility

- Cost data ใช้ **Assumed Margin** (30-40%) ไม่ใช่ Actual COGS → Profit ทุกตัวมี **Uncertainty Band** ที่ไม่ได้ Report
- Fallback ใน Exception handling: `df["cost"] = df["price"] * 0.70` — ใน Step 3 ใช้ `df["price"]` แต่ Column นี้อาจไม่ exist (ควรเป็น `df["unit_price"]`)

---

### 4. 🛡️ Verification & Robustness Check (คำแนะนำเพื่อความชัวร์)

#### Fix Immediately (ต้องแก้ก่อนใช้งาน)

| # | Issue | Fix |
|---|-------|-----|
| 1 | `is_pure_display` เป็นไปไม่ได้ | สร้าง `has_price_promo = (has_feature==1) \| (coupon==1)` แยกจาก `has_display` แล้วใช้ `is_pure_display = (display==1) & (price_promo==0)` |
| 2 | `log_unit_price` รวมอยู่ใน Lift Average | Filter ออก: `sig_lift = sig_lift[~sig_lift["Variable"].str.contains("log_unit_price")]` |
| 3 | ไม่มี Statistical Test | เพิ่ม `scipy.stats.mannwhitneyu` หรือ `ttest_ind` สำหรับ Lift comparison |

#### Optimization (จะทำให้ดีขึ้น)

| # | Issue | Suggestion |
|---|-------|------------|
| 4 | BCG Threshold = Arbitrary | ใช้ Median ของ lift และ ROI จริง หรือ K-means 4 clusters |
| 5 | ROI ไม่รวม Display Cost | ประเมิน Opportunity Cost ของ Display Space (เช่น $/sqft/week) แล้วบวกเข้า Investment |
| 6 | Halo Effect ถูกละเลย | เพิ่ม column `halo_benefit = -negative_cannibal * incremental_sales * margin` |
| 7 | Weighted Average Lift | ถ่วง Lift ด้วย Frequency ของแต่ละ Tactic: `weighted_lift = Σ(lift_i × freq_i) / Σ(freq_i)` |
| 8 | Sensitivity ของ Margin | เพิ่ม Confidence Band ให้ Net Profit Impact (แบบเดียวกับ Step 1 Sensitivity Analysis) |

#### Robustness Tests ที่ควรทำ

1. **Placebo Test สำหรับ Step 3b:** สุ่ม Shuffle display flag แล้วดูว่า "Lift" ยังมีอยู่หรือไม่
2. **Propensity Score Matching:** จับคู่ display weeks กับ non-display weeks ที่มี characteristics ใกล้เคียง
3. **Parallel Trends Check:** ก่อน Display period, Sales trend ของกลุ่ม treatment vs control ขนานกันหรือไม่
4. **Simpson's Paradox Check:** ดู Commodity-level trend ว่าขัดแย้งกับ Overall trend หรือไม่

---

### 5. ✅ Refined Conclusion (ข้อสรุปที่แนะนำให้ใช้แทน)

**สิ่งที่ควรพูด:**
> "จากข้อมูล Observational ซึ่ง**ยังไม่ได้ isolate causal effect ของ Display-only อย่างถูกต้อง** (เนื่องจาก bug ในนิยาม treatment group), เราพบว่า:
> 
> 1. โปรโมชั่นแบบ All-type มี Net Profit Impact ที่เป็นบวกสำหรับ **Pasta (+$1.37/wk)** และ **Syrups (+$3.03/wk)** แต่เป็นลบสำหรับ **Pasta Sauce (-$3.99/wk)** และ **Pancake Mixes (-$0.30/wk)**
> 2. ข้อสรุปว่า Display-only ดีกว่า All Promo **ยังไม่สามารถยืนยันได้** จนกว่าจะแก้ไข treatment group definition
> 3. BCG Classification อาจเปลี่ยนแปลงหาก recalculate หลังแก้ bug"

**สิ่งที่ห้ามพูด:**
> ~~"Display ทำให้กำไรดีขึ้นเพราะไม่กัดกร่อน Margin"~~ → ยังไม่มีหลักฐานเชิงสาเหตุ

---

## 💼 3. Business Review (Business Analyst Lens)

### Requirement Fit
- **ตอบโจทย์บางส่วน:** ✅ การแปลง Sales Lift → Net Profit Impact → ROI เป็น Framework ที่ถูกต้อง
- **ไม่ตอบโจทย์ส่วนสำคัญ:** ❌ ข้อเสนอ "Switch to Display" ยังไม่มี Evidence ที่เชื่อถือได้

### Insight Quality ("So What?")
- Waterfall Decomposition (Volume / Price / Cannibalization / Net) เป็น **framework ที่ดี** สามารถนำไปใช้ได้เมื่อตัวเลขถูกต้อง
- **คำแนะนำ Strategic (BCG)** มีประโยชน์แต่ Threshold ต้องปรับ
- **ไม่มี Confidence Interval** → ผู้บริหารไม่สามารถประเมิน Risk ได้

### Blind Spots
1. **ทำไมไม่แยก Feature-only analysis?** ถ้า Display-only สำคัญ ทำไมไม่ทำ Feature-only comparison ด้วย
2. **ไม่มี Time Dimension:** Profitability อาจเปลี่ยนตาม Season — ควรทำ Monthly/Quarterly Breakdown
3. **ไม่มี Geographic Dimension:** Store-level variation ถูกล้างออกด้วย Average → อาจพลาด Regional Insights
4. **Customer Behavior ถูกมองข้าม:** Display อาจ drive "impulse buy" ที่ Basket Size เพิ่มแต่ Repeat Rate ลด — ไม่มีข้อมูลนี้

---

## 💡 4. Recommendations (Action Items)

### Fix Immediately (Priority 1 — ก่อนใช้ผลลัพธ์ใดๆ)

1. **แก้ `has_any_promo` Definition** ใน step0 หรือสร้าง flag ใหม่ `has_price_promo` ที่ไม่รวม display:
   ```python
   df["has_price_promo"] = (
       (df["has_feature"] == 1) | (df["coupon"] == 1)
   ).astype(int)
   ```
   แล้วใน Step 3b ใช้:
   ```python
   is_pure_display = (is_display_week == 1) & (has_price_promo_week == 0)
   ```

2. **Filter `log_unit_price` ออก** จาก Lift Average ใน Step 3:
   ```python
   sig_lift = sig_lift[sig_lift["Variable"] != "log_unit_price"]
   ```

3. **Re-run Step 3b และ Step 3 vs 3b** หลังแก้ไข

### Optimization (Priority 2)

4. เพิ่ม **Statistical Significance Test** สำหรับทุก Lift comparison
5. ใช้ **Weighted Average** สำหรับ Lift (ถ่วงด้วย Treatment Frequency)
6. ปรับ **BCG Thresholds** ให้เป็น Data-driven (Median หรือ Clustering)
7. เพิ่ม **Confidence Band** สำหรับ Profit estimates (Sensitivity to Margin)

---

> **Audit Signed Off By:** AI Senior Data Governance & Strategy Auditor + Principal Causal Inference Expert  
> **Next Action Required:** แก้ Red Flag #1 → Re-run → Re-audit
