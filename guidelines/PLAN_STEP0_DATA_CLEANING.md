# 📋 Project Plan: Step 0 — Data Cleaning & Preparation

**วันที่:** 2026-02-10
**ไฟล์:** `step0_data_cleaning.py`
**สถานะ:** ✅ รันสำเร็จแล้ว

---

## 🎯 เป้าหมาย
ทำความสะอาดข้อมูลและเตรียม analysis-ready dataset สำหรับ Step 1 และ Step 2

## 📊 ข้อมูลนำเข้า (Raw Data)
| ไฟล์ | แถว | คีย์ |
|------|------|------|
| `dh_transactions.csv` | 5,197,681 | basket, upc, store, household |
| `dh_product_lookup.csv` | 927 | upc |
| `dh_causal_lookup.csv` | 351,372 | upc, store, week |
| `dh_store_lookup.csv` | 387 | store |

## 🔧 ขั้นตอนการทำงาน (7 Sections)

### Section 1-2: Load & Quality Overview
- Load ทั้ง 4 ไฟล์
- ตรวจ missing values, duplicates, data types

### Section 3: UPC Integrity Check
- ตรวจว่า UPC ใน transactions มีอยู่ใน product lookup ครบไหม
- ตรวจ store coverage ระหว่าง transactions กับ store lookup

### Section 4: Product Size Cleaning (หลัก)
**ปัญหาที่พบ:** 131/927 rows มี product_size ไม่เป็นมาตรฐาน

| ปัญหา | ตัวอย่าง | วิธีแก้ |
|--------|---------|---------|
| KH# codes | `KH# 71916` | ดึง size จาก product_description |
| Prefix codes | `P    16 OZ`, `CR   16 OZ` | ตัด prefix ออก |
| หน่วยต่างกัน | `1 LB`, `26 OUNCE`, `12 FL OZ` | แปลงเป็น OZ (1 LB=16 OZ) |
| เศษส่วน | `31 1/2 OZ`, `6 1/2 OZ` | แปลงเป็นทศนิยม |
| Compound | `6 LB 11 OZ` | รวมเป็น OZ เดียว |
| Placeholder | `##########`, `NO TAG`, `CUST REQST` | ดึงจาก desc หรือ UNKNOWN |
| Typo | `12.00Z` | แก้เป็น `12 OZ` |
| Trailing period | `26 OZ.` | ตัด `.` ออก |

### Section 5: Additional Quality Checks
- Transaction outliers (negative sales, zero sales)
- Coupon usage distribution
- Time coverage (week/day range)
- Promo type distribution (feature_desc, display_desc)
- Geography & Commodity distribution

### Section 6: Create Analysis-Ready Dataset
- Merge: Transactions + Products + Causal/Promo + Stores
- สร้าง derived columns:
  - `unit_price` = dollar_sales / units
  - `gross_profit` = dollar_sales × 30%
  - `has_feature` = 1 ถ้ามี feature (ไม่ใช่ "Not on Feature")
  - `has_display` = 1 ถ้ามี display (ไม่ใช่ "Not on Display")
  - `has_any_promo` = 1 ถ้ามี feature/display/coupon อย่างใดอย่างหนึ่ง

### Section 7: Export
- `output/clean_data/products_clean.csv` — products ที่ clean แล้ว
- `output/clean_data/analysis_ready.csv` — dataset พร้อมวิเคราะห์
- `output/reports/product_size_cleaning_log.csv` — log การแก้ไข
- `output/reports/data_cleaning_report.txt` — สรุปรายงาน

## ✅ ผลลัพธ์ (ที่รันแล้ว)
- Fixed: **192 rows** | Valid OZ: **916/927** | Unknown: **9**
- UPC Integrity: **100%** (0 unmatched)
- Final dataset: **5,197,681 rows × 25 cols**
- Promo coverage: **381,746 rows (7.3%)**

## 🏃 วิธีรัน
```bash
.\.venv\Scripts\python.exe step0_data_cleaning.py
```
