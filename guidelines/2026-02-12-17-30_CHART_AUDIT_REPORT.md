# Chart Audit Report — 2026-02-12

## Original User Intent
ใช้ data_analyst_qa + casual_inference_qa skills เพื่อ audit กราฟทั้งหมด → วางแผนแก้ไข → เลือกกราฟสำหรับ presentation

## Summary
ตรวจสอบ 35 charts / 7 directories ผ่าน 3 Lens (Statistics, Visualization, Business)

### Issues Found
- **4 Critical**: Label overlap, misleading title, waterfall precision, pre-trend causal concern
- **4 Moderate**: Redundant charts, cannibalization label, misleading "doesn't matter" title, Y-axis scale
- **2 Minor**: Raw column names, color inconsistency

### Presentation Selection
- **12 charts** เลือกใช้ได้ทันที
- **3 charts** ต้องแก้ก่อนใช้
- **6 charts** ไม่แนะนำใช้ (ซ้ำซ้อน/misleading)

## Reasoning
ใช้ framework ตาม data_analyst_qa (3 lens) + casual_inference_qa (Pearl's framework, pre-trend check) เพื่อให้ audit ครอบคลุมทั้ง technical correctness, communication accuracy, และ business value
