# 📋 Step 3 Profitability Fix Plan
**วันที่:** 2026-02-12
**ที่มา:** Audit จาก 3 Skills (Data Analyst QA, Causal Inference QA, Data Science Strategist)

## ปัญหาที่พบ (7 ข้อ)

| # | ปัญหา | Severity | ไฟล์ | Status |
|---|--------|----------|------|--------|
| 1 | `step3_fixed.py` มี NameError | ⛔ Critical | step3_fixed.py | ✅ ลบไฟล์ (obsolete) |
| 2 | Waterfall chart bottom ผิด | ⚠️ High | step3_profitability_optimization.py | ✅ Fixed |
| 3 | Step 3b ไม่หัก Cannibalization | ⛔ Critical | step3b_profitability_display.py | ✅ Fixed |
| 4 | ROI definition ไม่ consistent | ⛔ Critical | ทั้ง 2 ไฟล์ | ✅ Fixed |
| 5 | Display+PriceCut confounding | ⚠️ High | step3b_profitability_display.py | ✅ Fixed |
| 6 | Comparison fragile fallbacks | ⚠️ Medium | step3_vs_3b_profit_comparison.py | ✅ Fixed |
| 7 | ไม่มี ROI comparison chart | ⚠️ Medium | step3_vs_3b_profit_comparison.py | ✅ Added |

## การแก้ไขหลัก
- **step3**: เพิ่ม consistent columns (Sales Lift %, Profit Impact $), แก้ waterfall chart
- **step3b**: Rewrite ใหม่ — pure display isolation, cannibalization, consistent ROI formula
- **comparison**: Rewrite ใหม่ — ใช้ columns ตรงๆ, เพิ่ม ROI chart + executive summary
