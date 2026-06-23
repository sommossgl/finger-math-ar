# 🖐 Finger Math AR — BU1 Gamification (prototype v0.1)

เกม AR คณิตศาสตร์สำหรับเด็กประถม — เห็นโจทย์แล้ว **ชูนิ้วตอบ** กล้องนับนิ้ว 2 มือ (0–10) ตอบถูก = ดาวระเบิด + เลเวลอัป

**Tech stack:** Python 3.11 · OpenCV · MediaPipe Hands · NumPy
**ประเภท AR:** webcam-overlay (ใช้กล้องแล็ปท็อป ไม่ต้องมีอุปกรณ์พิเศษ)

---

## ติดตั้ง

```bash
cd BU1_Tech/projects/Gamification
python3 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# โหลดไฟล์โมเดล HandLandmarker (จำเป็น — mediapipe 0.10.30+ ใช้ Tasks API)
curl -sSL -o hand_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
```

> **หมายเหตุเวอร์ชัน:** mediapipe 0.10.30+ ตัด legacy `mp.solutions.hands` ออก โค้ดนี้จึงใช้ **Tasks API** (`HandLandmarker`) ที่ต้องมีไฟล์ `hand_landmarker.task`
> ตอนรันจะเห็น log `XNNPACK delegate` / `NORM_RECT...` — **เป็น warning ปกติของ mediapipe ไม่กระทบการเล่น**

## เล่น

```bash
python math_ar_game.py
```

> macOS: ครั้งแรกระบบจะถาม **สิทธิ์เข้าถึงกล้อง** ให้กด Allow (System Settings → Privacy → Camera)

| ปุ่ม | ทำอะไร |
|---|---|
| `Q` / `Esc` | ออกจากเกม |
| `N` | ข้ามข้อ |
| `R` | รีเซ็ตคะแนน |

---

## วิธีเล่น
1. เห็นโจทย์ด้านบน เช่น `3 + 4 = ?`
2. ชูนิ้วให้ครบคำตอบ (ใช้ 2 มือได้ ถึง 10 นิ้ว)
3. **ชูค้างไว้** จนแถบเขียวเต็ม → ตอบถูก! 🎉
4. ตอบถูกครบ 5 ข้อ → เลเวลอัป (บวกในกรอบ 5 → บวกในกรอบ 10 → ลบ → ผสม)

## โครงไฟล์
```
Gamification/
├── hand_tracker.py     # MediaPipe wrapper + ตรรกะนับนิ้ว (reuse ได้)
├── math_ar_game.py     # เกมหลัก (loop, โจทย์, คะแนน, เอฟเฟกต์)
├── requirements.txt
└── README.md
```

---

## สถานะ & ขั้นถัดไป (รอ CEO ตัดสิน)
- ✅ v0.1 prototype: นับนิ้ว + บวก/ลบ + เลเวล + เอฟเฟกต์ฉลอง
- ⏭ ถัดไป (เสนอ): เสียง/เพลงเด็ก, ฟอนต์ไทย + โหมดภาษาไทย, gesture เพิ่ม (กำหมัด=ข้าม, ชู 👍=เริ่ม), โหมดคูณ/หาร, ระบบดาวสะสม + รายงานครู, แพ็กเกจ `.exe`/`.app` ให้ครูเปิดง่าย

> ⚠️ verify บนเครื่องนี้ทำได้แค่ระดับ syntax/import (ไม่มี webcam ใน environment) — ต้องทดสอบจริงบนเครื่องมีกล้องก่อนนำเข้าห้องเรียน
