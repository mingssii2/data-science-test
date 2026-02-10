# Causal Incrementality: Stop Guessing, Start Measuring

## The "Hook": Are You Wasting 50% of Your Ad Budget?
"ครึ่งหนึ่งของงบโฆษณาที่เสียไปคือเรื่องเปล่าประโยชน์... ปัญหาคือเราไม่รู้ว่าครึ่งไหน"  
ประโยคนี้ยังเป็นจริงในหลายองค์กร การดูแค่ยอดขายเฉลี่ยช่วงโปรโมชั่น ไม่ใช่คำตอบ เพราะมันไม่ได้บอกว่า **"ถ้าไม่จัดโปรโมชั่น ยอดขายจะเป็นเท่าไหร่?"** เราอาจกำลังจ่ายเงินเพื่อซื้อยอดขายที่น่าจะได้มาฟรีๆ อยู่แล้ว (Subsidizing organic sales)

---

## Our Solution: The "True Lift" Engine

เราใช้ **AI & Econometrics** (เศรษฐมิติ) วิเคราะห์ข้อมูลเชิงลึกในระดับสาขาและสัปดาห์ เพื่อหา **Causal Effect** (ผลลัพธ์ที่เป็นเหตุเป็นผลจริงๆ) ของทุกบาททุกสตางค์ที่ใช้ไป
*   **Isolate The Signal:** ตัดปัจจัยรบกวน เช่น ทำเลดี, ลูกค้าประจำ, ช่วงเทศกาล ออกไป ให้เหลือแค่ผลจากการจัดโปรโมชั่นเพียวๆ
*   **Measure Incremental Value:** ไม่ใช่แค่ดูยอดขายรวม (Total Sales) แต่ดูยอดขายส่วนเพิ่ม (Incremental Sales & Profit) ที่เกิดจากโปรโมชั่นจริงๆ

---

## Key Business Insights (The "Aha!" Moment)
จากการรันโมเดลวิเคราะห์ข้อมูลจริง เราพบคีย์สำคัญดังนี้:

*   **1. Feature & Display are Kings:** กิจกรรม **In-store Feature** และ **Display** สร้างยอดขายส่วนเพิ่ม (True Lift) ได้สูงที่สุด เพราะเป็นการกระตุ้น Impulse Purchase อย่างแท้จริง ไม่ใช่แค่การลดราคาให้คนที่ตั้งใจมาซื้ออยู่แล้ว
*   **2. Coupon Caution:** **Coupon Types** มักแสดงผลลัพธ์ที่ผสมผสาน บางครั้งอาจเป็นการ "แจกส่วนลดฟรี" ให้ลูกค้าเดิม (Canonical Selection Bias) โดยไม่ได้ดึงยอดขายใหม่เข้ามามากเท่าที่ควร
*   **3. Synergy Multiplier:** การทำ Feature **คู่กับ** Display ให้ผลลัพธ์แบบทวีคูณ (Synergy Effect) มากกว่าทำแยกกันอย่างชัดเจน ควรวางแผนสื่อสาร ณ จุดขายให้สอดคล้องกัน

---

## Project USP: Why This Matters?
**"Scientific Precision over Gut Feeling"**
โมเดลของเราสอบผ่านการทดสอบความแม่นยำทางวิทยาศาสตร์ (Robustness Checks) เช่น การทำ **Placebo Test** (ทดสอบกับข้อมูลสุ่ม) เพื่อยืนยันว่าผลลัพธ์ที่ได้ไม่ใช่เรื่องบังเอิญ เรากล้าการันตีได้ว่า **"ทุก % Lift ที่โชว์ คือของจริง ไม่ใช่ภาพลวงตา"**

---

## Business Impact & ROI
1.  **Budget Optimization:** สามารถโยกงบประมาณจากกิจกรรมที่ ROI ต่ำ (Low Lift) ไปสู่กิจกรรมที่ ROI สูง (High Lift) ได้ทันที
2.  **Strategic Pricing:** เข้าใจความอ่อนไหวต่อราคาของสินค้าแต่ละตัว (Commodity Sensitivity) เพื่อตั้งราคาโปรโมชั่นให้ได้กำไรสูงสุด
3.  **Measurable Growth:** เปลี่ยนคำว่า "น่าจะดี" ให้เป็นตัวเลข "Incremental Profit" ที่วัดผลได้จริง ($)

---

## Recommendation & Next Steps
**อนุมัติให้ปรับสัดส่วนงบประมาณตาม Promo Leaderboard**
*   **Immediate Action:** เพิ่มความถี่และงบประมาณให้กับ **Top 3 Promo Types** ตามผลลัพธ์ใน Leaderboard
*   **Stop:** ยกเลิกหรือปรับปรุงกิจกรรมที่แสดงผลลัพธ์เป็นศูนย์หรือติดลบ (No Significant Incrementality)
*   **Next Phase:** วิเคราะห์ผลกระทบระยะยาว (Post-Promo Dip) เพื่อดูว่า "ได้ยอดวันนี้ เสียยอดวันหน้าหรือไม่?" ใน **Step 2**

*(Next Step: Execute `step2_promo_decay_timing.py`)*
