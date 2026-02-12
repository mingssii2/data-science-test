# Project Technical Deep Dive: Profitability Optimization & ROI Framework (Step 3)

## 1. Project Title & Metadata
*   **Project Name:** Retail Promotion Effectiveness — Profitability Optimization
*   **Team:** Data Science & Analytics Team
*   **Tech Stack:** Python (Pandas), Financial Modeling, BCG Matrix Framework
*   **Input Data:**
    *   `analysis_ready.csv` (Step 0)
    *   `products_master_with_cost.csv` (Step 0)
    *   `commodity_lift.csv` (Step 1)
    *   `cannibalization_summary.csv` (Step 2)
*   **Output Data:**
    *   `results/product_profit_waterfall.csv` — Full P&L breakdown
    *   `results/strategic_recommendations.csv` — Action Plan per Commodity
*   **Charts:**
    *   `charts/step3_profitability/waterfall_*.png`
    *   `charts/step3_profitability/02_promo_optimization_matrix.png`

## 2. Executive Summary
Step 3 คือบทสรุปของ Series "Retail Promotion Effectiveness" — เราผสานข้อมูลจากทุกขั้นตอน
(Cost จาก Step 0 + Lift จาก Step 1 + Cannibalization จาก Step 2) เพื่อตอบคำถามเดียว:
**"สรุปแล้ว เราควรอัดฉีดเงินไปที่สินค้าตัวไหน... เพื่อให้ได้กำไรสูงสุด?"**

เราใช้โมเดล **Net Profit Waterfall** แจกแจงที่มาของกำไร และสร้าง **Promo Optimization Matrix (BCG Style)** เพื่อจัดกลุ่มสินค้าและกำหนดกลยุทธ์

**Key Strategic Segmentations:**
*   **Star (Hero):** สินค้าดาวรุ่ง ROI สูง + Lift สูง
*   **Cash Cow:** สินค้าทำเงิน ROI สูง แต่ Lift ต่ำ (เน้นกำไร)
*   **Question Mark:** สินค้า ROI ต่ำ แต่ Lift สูง (ต้องแก้ปัญหา)
*   **Dog:** สินค้า ROI ต่ำ + Lift ต่ำ (ควรเลิกจัดโปรฯ)

## 3. Problem Statement
Many retailers fall into the **"Volume Trap"**:
1.  **Revenue Illusion:** ดีใจที่ยอดขายโต แต่ลืมนับต้นทุนส่วนลด (Markdown Cost)
2.  **Hidden Costs:** ลืมหักค่า Cannibalization (ยอดที่ขโมยมา)
3.  **One Strategy Fits All:** ใช้โปรโมชั่นแบบเดียวกันกับสินค้าทุกตัว ทั้งที่บทบาทต่างกัน

**Goal:** เปลี่ยน "Gut Feeling" เป็น **"Data-Driven ROI"** ที่แม่นยำที่สุด

## 4. Methodology & Logical Reasoning

### 4.1 Net Profit Waterfall Model (The Math)
เราคำนวณกำไรสุทธิจากการทำโปรโมชั่น (Net Profit Impact) ด้วยสูตร:

`Net Impact = Volume Effect + Price Effect + Cannibalization Cost + Halo Benefit`

1.  **Volume Effect (+):** กำไรจากยอดขายส่วนเพิ่ม (Incremental Units × Margin)
2.  **Price Effect (-):** ต้นทุนจากการลดราคา (Total Promo Units × Discount Amount)
3.  **Cannibalization Cost (-):** กำไรที่หายไปจากการแย่งยอดสินค้าอื่น
4.  **Halo Benefit (+):** กำไรที่ได้เพิ่มจากการดึงยอดให้ Category (เฉพาะสินค้าที่มี Halo)

### 4.2 ROI Calculation
`ROI (%) = (Net Profit Impact / Investment) × 100`
*   **Investment** = Markdown Cost (ค่าส่วนลดทั้งหมดที่จ่ายไป)

### 4.3 Strategic Matrix (BCG Framework)
*   **X-Axis:** ROI (%)
*   **Y-Axis:** Sales Lift (%)
*   **Median Thresholds:** ใช้ค่า Median ของ Portfolio เป็นเกณฑ์แบ่ง Quadrant (Dynamic Cutoff)

## 5. Technical Insights & Findings (Real Data Analysis)

ตารางสรุปกลยุทธ์จาก `strategic_recommendations.csv`:

| Commodity | Role (BCG) | ROI | Lift | Recommended Strategy |
|-----------|------------|-----|------|----------------------|
| **Syrups** | 🐮 **Cash Cow** | **+121.8%** | 27.2% | **Reduce Discount Depth:** กำไรดีมาก ลดแลกแจกแถมน้อยลงหน่อยก็ได้ |
| **Pancake Mixes** | ⭐ **Star** | **+35.3%** | **30.1%** | **Maintain Fre & Max Visibility:** พระเอกตัวจริง! อัดฉีดงบไม่อั้น |
| **Pasta** | 🐮 **Cash Cow** | **+5.3%** | 19.4% | **Reduce Discount Depth:** กำไรมีแต่บาง โฟกัสที่ Margin |
| **Pasta Sauce** | ❓ **Question Mark** | **-88.3%** | **30.1%** | **Investigate Cannibalization:** ขายดีแต่ขาดทุนย่อยยับ (เพราะ Cannibalization สูง) |

**Analysis Deep Dive:**
*   **Pasta Sauce:** เป็นเคสศึกษา Classic ของ "Loss Leader" — Lift สูงมาก (30%) แต่ ROI ติดลบหนัก (-88%) เพราะโดน Cannibalization Cost กินกำไรหมด
*   **Syrups:** เป็น "Hidden Gem" — ROI ทะลุ 121% แสดงว่าโปรโมชั่นมีประสิทธิภาพสูงมากในการเปลี่ยนยอดขายเป็นกำไร

## 6. Key Knowledge Applied
*   **Managerial Accounting:** Net Profit Analysis, Contribution Margin
*   **Strategic Portfolio Management:** BCG Matrix Application
*   **Data Integration:** Complex Merging (Step 0, 1, 2 data pipelines)
*   **Automation:** Auto-segmentation logic based on data distribution (Median split)

## 7. Challenges & Solutions
| ความท้าทาย | วิธีแก้ |
|------------|---------|
| ต้นทุน (Cost) ไม่ครบ 100% | ใช้ Fallback Logic: Assumed 30% Margin สำหรับสินค้าที่ไม่มี Cost Master |
| ROI ติดลบ (Undefined) | Trap Division by Zero และแยกเคส Negative Net Impact |
| Threshold ในการแบ่งกลุ่ม | ใช้ Median (Data-Driven) แทน Fixed Number เพื่อความแฟร์ |

## 8. Detailed Action Plan
1.  **Immediate Action:** ลดงบโปรฯ **Pasta Sauce** ทันที หรือเปลี่ยนไปทำ Bundle Pack แก้ Cannibalization
2.  **Golden Opportunity:** ขยายผล **Pancake Mixes** (Star) — ลองเพิ่มความถี่ หรือทำสื่อโฆษณาเพิ่ม
3.  **Profit Harvesting:** **Syrups (Cash Cow)** — ลองขึ้นราคาโปรฯ เล็กน้อย (Test Price Elasticity) เพื่อกินกำไรเพิ่ม
