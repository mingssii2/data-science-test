# Baseline Audit Scorecard

**Date:** 2026-02-11
**Dataset Status:** ✅ READY

## 1. Data Integrity & Trust
| Metric | Result | Status | Threshold |
|--------|--------|--------|-----------|
| **UPC Coverage** | 100.00% | PASS | >= 99.5% |
| **Store Coverage** | 100.00% | PASS | >= 99.9% |
| **Week Continuity** | PASS | PASS | No Gaps |
| **Negative Sales** | 4,504 rows | INFO | 0 (Strict) |

## 2. Business Logic Verification
- **Coupon Effect:** ✅ Verified (Lower Price)
- **Geography Logic:** 0 stores with multiple geographies (Should be 0)

## 3. Retail Health
- **Zero/Neg Price:** 9,585 txns
- **Avg Implied Price:** $1.52

## 4. Use Case Readiness
| Use Case | Status | Reason |
|----------|--------|--------|
| **Promo Incrementality** | ✅ READY | Dependent on UPC & Store coverage |
| **Price Elasticity** | ⚠️ CAUTION | Implied prices vary; Coupon effect needs handling |
| **Forecasting** | ✅ READY | Time continuity check |

