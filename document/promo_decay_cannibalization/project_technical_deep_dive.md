# Project Technical Deep Dive: Promo Decay & Cannibalization Analysis (Advanced Step 2)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness — Cannibalization & Advanced IRF
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Statsmodels OLS/HC1, Pandas, NumPy), Causal Inference (Event Study)
*   **Input Data:** `clean_data/analysis_ready.csv` (จาก Step 0)
*   **Output Data:**
    *   `results/cannibalization_summary.csv` — ตาราง Cannibalization Rate per Commodity
    *   `results/irf_*.csv` — IRF Data (ถ้ามี run แยก)
*   **Charts:**
    *   `charts/step2_promo_decay/04_category_cannibalization.png`
    *   `charts/step2_promo_decay/01_impulse_response_curve.png`

## 2. Executive Summary
เอกสารส่วนนี้ขยายความจาก Step 2 (Timing) โดยเจาะลึกที่ **"Cannibalization" (การแย่งยอดขาย)**
คำถามสำคัญคือ: **"ยอดขายที่เพิ่มขึ้น มาจากลูกค้าใหม่ (New Demand) หรือแค่แย่งลูกค้าจากสินค้าอื่นในร้าน (Switching)?**

เราใช้การวิเคราะห์เปรียบเทียบ **Item Lift vs. Category Lift** เพื่อหาคำตอบ
**ผลการค้นพบที่น่าทึ่ง (Real Data):**
*   **Pasta Sauce:** ยอด Item โต +21% แต่ Category โตแค่ +6% → **70% คือการแย่งยอด (Cannibalization)**
*   **Pancake Mixes:** ยอด Item โต +3% แต่ Category โตระเบิด +15% → **Halo Effect (Growth)** (ซื้อแป้งแล้วซื้ออย่างอื่นด้วย)

## 3. Problem Statement
การดูแค่ "ยอดสินค้าที่จัดโปรฯ" (Item-Level Lift) เป็นภาพลวงตาที่อันตรายที่สุด
ถ้าคุณลดราคา Brand A แล้วขายดีขึ้น 100 ชิ้น แต่ทำให้ Brand B ขายได้น้อยลง 100 ชิ้น...
**สรุปร้านค้าไม่ได้อะไรเลย (Zero Sum Game)** แถมยังเสีย Margin ค่าลดราคาไปฟรีๆ

**Goal:** แยกแยะระหว่าง **"True Category Growth"** กับ **"Cannibalization"**

## 4. Methodology & Logical Reasoning

### 4.1 Theory: The "Growth vs. Steal" Equation
เราวัดค่า 2 ระดับพร้อมกัน:
1.  **Item Lift (%):** ยอดขายของสินค้า *ที่จัดโปรฯ* เพิ่มขึ้นเท่าไหร่?
2.  **Category Lift (%):** ยอดขายรวมของ *ทั้งหมวดสินค้า* เพิ่มขึ้นเท่าไหร่?

สูตรคำนวณ Cannibalization Rate:
`Cannibal Rate = (Item Lift - Category Lift) / Item Lift`

*   **Rate > 0 (Positive):** มีการแย่งยอด (Cannibalization)
*   **Rate ≈ 100%:** แย่งยอดมาทั้งหมด (Category ไม่โตเลย)
*   **Rate < 0 (Negative):** เกิด Halo Effect (Category โตมากกว่า Item ที่จัดโปรฯ เสียอีก)

### 4.2 Analytical Model
ใช้ Regression Model ระดับ Category-Store-Week:
```
log(Category_Sales) ~ Any_Item_On_Promo + Store_FE + Week_FE
```
*   **Independent Variable:** `is_promo_any_item` (1 ถ้ามีสินค้าใดสินค้าหนึ่งในหมวดจัดโปรฯ)
*   **Control:** Fixed Effects เพื่อขจัดปัจจัยฤดูกาลและทำเล

## 5. Technical Insights & Findings (Real Data Analysis)

ตารางสรุป Cannibalization จาก `cannibalization_summary.csv`:

| Commodity | Item Lift (Gross) | Category Lift (Net) | Cannibalization Rate | สถานะ (Status) |
|-----------|------------------|---------------------|----------------------|----------------|
| **Pancake Mixes** | 3.32% | **15.85%** | **-378%** | 🟢 **Growth (Synergy/Halo)** |
| **Syrups** | 6.12% | **9.26%** | **-51%** | 🟢 **Growth (Synergy/Halo)** |
| **Pasta** | 8.96% | 5.11% | **43%** | 🔴 **Partial Cannibalization** |
| **Pasta Sauce** | **21.00%** | 6.37% | **70%** | 🔴 **High Cannibalization** |

### เจาะลึกความหมายทางเทคนิค:
1.  **Pancake Mixes (The Helper):** สินค้านี้ทำหน้าที่เป็น **"Traffic Driver"** อย่างแท้จริง การจัดโปรฯ แพนเค้ก ทำให้คนซื้อสินค้าอื่นในหมวดเพิ่มขึ้นมหาศาล (อาจจะซื้อน้ำเชื่อม แป้ง หรือท็อปปิ้งเพิ่ม)
2.  **Pasta Sauce (The Greedy One):** แม้ Item Lift จะสูงถึง 21% (ดูเหมือนพระเอก) แต่จริงๆ แล้วมัน **"กินเพื่อน"** ไปถึง 70% — ลูกค้าแค่เปลี่ยนยี่ห้อซอสที่ซื้อ ไม่ได้ซื้อซอสเพิ่มขึ้นไปตุน
3.  **Pasta & Syrups:** อยู่ในโซนกลางๆ — มี Cannibalization บ้างแต่ Category ก็ยังโต

## 6. Key Knowledge Applied
*   **Market Basket Analysis logic:** ประยุกต์แนวคิด Cross-elasticity ในรูปแบบ Regression (Category Aggregation)
*   **Hierarchical Modelling:** วิเคราะห์ข้อมูล 2 ระดับ (Item vs Category) เพื่อหาความสัมพันธ์
*   **Business Consultant Thinking:** มองข้าม "ยอดขายสินค้า" ไปสู่ "ยอดขายรวมของร้าน" (Total Store View)

## 7. Challenges & Solutions
| ความท้าทาย | วิธีแก้ |
|------------|---------|
| Category Definition กว้าง/แคบไป | ใช้ Commodity Level ตามที่ระบุใน Data Master |
| Noise จากสินค้าตัวเล็กๆ | Include สินค้าทุกตัวใน Category Aggregation ไม่ใช่แค่ Top Sellers |
| P-value ความเชื่อมั่น | ตรวจสอบ Statistical Significance ของ Category Lift (พบว่า P-value < 0.05 ทุกตัว) |

## 8. Detailed Action Plan
1.  **Stop & Think:** ก่อนดีใจกับยอดขาย Pasta Sauce ที่โต 21%... ให้หักออก 70% ในใจว่าเป็นยอดที่ขโมยมา
2.  **Promote the Helper:** จัดโปรฯ Pancake Mixes ให้บ่อยขึ้น (หรือจับคู่กับสินค้าอื่น) เพราะมันช่วยดึงยอดทั้งหมวด
3.  **Cross-Merchandise:** ลองจัด Pasta Sauce คู่กับ Pasta (Bundle) เพื่อเปลี่ยน Cannibalization ให้เป็น Basket Building

---
