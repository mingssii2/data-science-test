# 📋 Project Selection Plan — Retail Data Science (2 วัน)

**วันที่:** 2026-02-10
**เป้าหมาย:** คัดเลือกโปรเจกต์ Data Science ที่สร้าง impact สูงสุดภายใน 2 วัน

## สรุปการตัดสินใจ

### โปรเจกต์ใหม่ 3 ตัว (เพิ่มเติม)
1. **Option G: Promo Cannibalization & Halo Effect Matrix** — วัด cross-product effects ของ promo
2. **Option H: Household LTV Segmentation + Promo Sensitivity** — RFM + coupon dependency scoring
3. **Option I: Promo Decay & Timing Optimizer** — Event study + post-promo dip analysis

### ผลการประเมิน (Top 4 จาก 12 ตัวเลือก)
| Rank | Project | Score /25 |
|------|---------|-----------|
| 1 | I: Promo Decay & Timing | 24 |
| 2 | A/#1: Promo Incrementality (DiD) | 23 |
| 3 | G: Cannibalization/Halo | 23 |
| 4 | B: Uplift Targeting (CATE) | 20 |

### แผนที่แนะนำ
- **Day 1:** Option A — Promo Incrementality (DiD + Fixed Effects)
- **Day 2:** Option I — Promo Decay & Timing + Executive Summary

### เหตุผล
- เสริมกันเป็น story เดียว: "Promotion Effectiveness & Optimization Playbook"
- Actionable ทันที: โยกงบ promo + กำหนด promo calendar
- Causal inference + Event study = ระดับ P&G/Unilever consulting

## อ้างอิง
- User request: Senior Retail Data Strategist analysis
- Data: 4 tables (transactions 5.2M, products 927, causal 351K, stores 387)
