# 🛒 Retail Promotion Effectiveness Analysis

โปรเจกต์ Data Science สำหรับวิเคราะห์ประสิทธิภาพของโปรโมชั่นสินค้าค้าปลีก (Retail Promotion Effectiveness) แบบครบวงจร ครอบคลุมตั้งแต่วิเคราะห์ Incrementality, Promotion Decay, Cannibalization ไปจนถึง Profitability Optimization เพื่อตอบโจทย์ทางธุรกิจในทุกมิติ

---

## 📋 ภาพรวมโครงการ (Project Overview)

ระบบวิเคราะห์นี้ถูกออกแบบมาเพื่อตอบคำถามเชิงกลยุทธ์ 4 ข้อหลัก:
1.  **True Lift**: โปรโมชั่นสร้างยอดขายส่วนเพิ่มได้จริงเท่าไหร่ (เมื่อหักผล Seasonal & Trend)?
2.  **Forward Buying**: หลังจบโปรฯ ยอดตกหนักแค่ไหน? (Customer Stockpiling)
3.  **Profitability**: คุ้มทุนหรือไม่? (ROI) เมื่อหักส่วนลดและต้นทุนสินค้า
4.  **Strategy Optimization**: ควรเปลี่ยนมาเน้น Display Promotion แทน Price Cut หรือไม่?

---

## 📦 ข้อมูลที่ต้องจัดเตรียม (Required Data Files)

> [!IMPORTANT]
> โฟลเดอร์ `data/` ไม่ได้ถูกรวมใน Git เนื่องจากไฟล์มีขนาดใหญ่ ผู้ใช้ต้อง**ดาวน์โหลดและวางไฟล์ CSV ทั้ง 4 ไฟล์**ลงในโฟลเดอร์ `data/` ด้วยตนเองก่อนรันสคริปต์

```
data/
├── dh_transactions.csv       # ตารางธุรกรรมการซื้อขาย (~256 MB)
├── dh_causal_lookup.csv       # ตาราง Promotion/Causal (~18 MB)
├── dh_product_lookup.csv      # ตารางข้อมูลสินค้า (~55 KB)
└── dh_store_lookup.csv        # ตารางข้อมูลร้านค้า (~4 KB)
```

### รายละเอียดแต่ละไฟล์

| ไฟล์ | คำอธิบาย | คอลัมน์ |
| :--- | :--- | :--- |
| **`dh_transactions.csv`** | ข้อมูลธุรกรรมรายรายการ (Transaction-level) | `upc`, `dollar_sales`, `units`, `time_of_transaction`, `geography`, `week`, `household`, `store`, `basket`, `day`, `coupon` |
| **`dh_causal_lookup.csv`** | ข้อมูลโปรโมชั่น/Causal ต่อสินค้า-ร้าน-สัปดาห์ | `upc`, `store`, `week`, `feature_desc`, `display_desc`, `geography` |
| **`dh_product_lookup.csv`** | ข้อมูล Master สินค้า (Product Dimension) | `upc`, `product_description`, `commodity`, `brand`, `product_size` |
| **`dh_store_lookup.csv`** | ข้อมูล Master ร้านค้า (Store Dimension) | `store`, `store_zip_code` |

---

## 📂 โครงสร้างไฟล์และขั้นตอนการทำงาน (Workflow)

โปรเจกต์แบ่งออกเป็น 4 เฟสหลัก ตามลำดับการทำงานดังนี้:

### 🛠️ Phase 0: Foundation (เตรียมข้อมูล)

| สคริปต์ (Script) | รายละเอียด (Description) |
| :--- | :--- |
| **`step0_data_cleaning.py`** | **[Run First]** สคริปต์ล้างข้อมูลหลัก รวมตาราง Transaction, Product, Causal สร้างไฟล์ `analysis_ready.csv` พร้อมคำนวณ Unit Cost และ Margin |
| **`step_baseline_audit.py`** | สคริปต์ตรวจสอบคุณภาพข้อมูล (Data Logic Check) เพื่อดูความสมบูรณ์ของข้อมูลก่อนนำไปวิเคราะห์ต่อ |

### 📈 Phase 1: Incrementality (วัดผลยอดขายส่วนเพิ่ม)

| สคริปต์ (Script) | รายละเอียด (Description) |
| :--- | :--- |
| **`step1_promo_incrementality.py`** | วิเคราะห์หา Incremental Sales ของแต่ละโปรโมชั่น โดยใช้โมเดล Regression ตัดผลกระทบของ Seasonality และ Trend |
| **`step1_visualizations.py`** | สร้างกราฟสรุปผลจาก Step 1 เช่น Waterfall Chart ของยอดขาย, Heatmap ของสินค้าแต่ละกลุ่ม |

### ⏳ Phase 2: Decay & Timing (วิเคราะห์ผลต่อเนื่องและระยะเวลา)

เฟสนี้มี 2 ส่วนคือ (2) วิเคราะห์ภาพรวม และ (2b) เจาะลึก Display Promotion

| สคริปต์ (Script) | รายละเอียด (Description) |
| :--- | :--- |
| **`step2_promo_decay_timing.py`** | **[Main Script]** วิเคราะห์ Decay (ตวามยืดเยื้อของผลโปรฯ), Post-Promo Dip (ยอดตกหลังโปรฯ), และหา Optimal Spacing (ความถี่ที่เหมาะสม) |
| **`step2b_promo_decay_display.py`** | วิเคราะห์เจาะจงเฉพาะ **Display Promotion** เพื่อดูว่าโปรฯ แบบเน้นโชว์สินค้า (ไม่ลดราคาหนัก) สร้างพฤติกรรมซื้อตุนน้อยกว่าหรือไม่ |
| **`step2_vs_2b_comparison.py`** | เปรียบเทียบผลลัพธ์ระหว่าง Step 2 (รวมทุกโปรฯ) vs Step 2b (Display) เพื่อดูข้อดีของ Display Strategy |

### 💰 Phase 3: Profitability (วิเคราะห์กำไรและ ROI)

เฟสนี้เน้นเรื่องเงินและกำไรสุทธิ เปรียบเทียบระหว่างโปรฯ ทั่วไปกับ Display Only

| สคริปต์ (Script) | รายละเอียด (Description) |
| :--- | :--- |
| **`step3_profitability_optimization.py`** | **[Main Script]** คำนวณกำไรสุทธิ (Net Profit) และ ROI ของโปรโมชั่น โดยหักต้นทุนสินค้าและค่า Cannibalization (การแย่งยอดขายสินค้าอื่น) |
| **`step3b_profitability_display.py`** | คำนวณกำไรและ ROI เจาะจงเฉพาะ **Display Only** เพื่อพิสูจน์สมมติฐานว่า Display ให้ ROI สูงกว่าเพราะไม่เสีย Margin |
| **`step3_vs_3b_profit_comparison.py`** | สร้าง Dashboard เปรียบเทียบความสามารถในการทำกำไร (Profitability) ระหว่าง Price Promo vs Display Only เพื่อสรุปคำแนะนำเชิงกลยุทธ์ |

---

## 🚀 วิธีการใช้งาน (Usage Instructions)

รันคำสั่งใน Terminal ตามลำดับขั้นตอนเพื่อให้ได้ผลลัพธ์ที่ถูกต้องที่สุด:

### 1. ติดตั้ง Library ที่จำเป็น
```bash
pip install pandas numpy matplotlib seaborn statsmodels networkx
```

### 2. รันตามลำดับ (Step-by-Step Execution)

**Step 0: Data Prep** (ต้องทำก่อนเสมอ)
```bash
python step0_data_cleaning.py
```

**Step 1: Incrementality**
```bash
python step1_promo_incrementality.py
python step1_visualizations.py
```

**Step 2: Decay & Timing Analysis**
```bash
python step2_promo_decay_timing.py
python step2b_promo_decay_display.py
python step2_vs_2b_comparison.py
```

**Step 3: Profitability Analysis**
```bash
python step3_profitability_optimization.py
python step3b_profitability_display.py
python step3_vs_3b_profit_comparison.py
```

---

## 📊 ผลลัพธ์ที่สำคัญ (Key Outputs)

ไฟล์ผลลัพธ์ทั้งหมดจะอยู่ในโฟลเดอร์ `output/` โดยแบ่งเป็น:

*   **`output/results/`**: ไฟล์ CSV ตารางข้อมูลดิบทางสถิติ
    *   `product_profit_waterfall.csv`: ตารางสรุปกำไรรายสินค้า (Step 3)
    *   `impulse_response_overall.csv`: ค่า Decay Curve (Step 2)
    *   `display_profitability.csv`: ตารางกำไรของ Display Only (Step 3b)
*   **`output/charts/`**: กราฟสรุปผลสำหรับผู้บริหาร
    *   `comparison_step3_vs_3b/01_profit_impact_comparison.png`: กราฟแท่งเปรียบเทียบกำไรชัดเจน
    *   `step2_promo_decay/01_impulse_response_overall.png`: กราฟแสดงพฤติกรรมการซื้อหลังจบโปรฯ

---

## 💡 Technical Concepts

*   **Fixed Unit Cost Model**: การคำนวณต้นทุนสินค้าคงที่เพื่อวัดกำไรที่แท้จริง (Step 0)
*   **Impulse Response Function (IRF)**: เทคนิคทางเศรษฐมิติเพื่อวัดผลกระทบของ Event ในช่วงเวลาต่างๆ (Step 2)
*   **Cannibalization**: การวัดว่าโปรโมชั่นแย่งยอดขายจากสินค้าอื่นในกลุ่มเดียวกันหรือไม่ (Step 2 & 3)

## 🤝 ทีมพัฒนา
**Data Science & Analytics Team**
สำหรับรายละเอียดเชิงลึกทางเทคนิค กรุณาอ่านเอกสารในโฟลเดอร์ `document/`.
