"""
math_ar_game.py — "Finger Math" AR เกมคณิตสำหรับเด็กประถม
══════════════════════════════════════════════════════════
เด็กเห็นโจทย์ (เช่น 3 + 4 = ?) แล้วชูนิ้วตอบ
กล้องนับนิ้วทั้ง 2 มือ (0–10) → ถ้าถูกค้างไว้ครู่นึง = ดาวระเบิด + เลเวลอัป!

Tech stack: Python 3.11 + OpenCV + MediaPipe + NumPy
ปุ่ม:  Q = ออก  ·  N = ข้ามข้อ  ·  R = เริ่มคะแนนใหม่

[💻 Cap (Developer, BU1)] — BU1 Gamification prototype v0.1
"""

import random
import time

import cv2
import numpy as np

from hand_tracker import HandTracker

# ─────────────────── ค่าคงที่ของเกม ───────────────────
CAM_W, CAM_H = 1280, 720
HOLD_SECONDS = 1.1          # ต้องชูนิ้วคำตอบค้างไว้กี่วินาทีถึงนับว่าตอบ
CELEBRATE_SECONDS = 1.6     # เวลาฉลองหลังตอบถูก
LEVEL_UP_EVERY = 5          # ตอบถูกกี่ข้อถึงเลเวลอัป

# สี (BGR)
WHITE = (255, 255, 255)
YELLOW = (60, 220, 255)
GREEN = (80, 230, 120)
RED = (80, 80, 240)
BLUE = (240, 180, 60)
PURPLE = (220, 120, 200)

CHEERS = ["GREAT!", "AWESOME!", "SUPER!", "WELL DONE!", "YOU GOT IT!", "BRILLIANT!"]


# ─────────────────── ตัวสร้างโจทย์ ───────────────────
def make_problem(level):
    """สร้างโจทย์ให้คำตอบอยู่ในช่วง 0–10 (นับนิ้ว 2 มือได้)"""
    if level == 1:                       # ป.1 — บวกในกรอบ 5
        a = random.randint(0, 4)
        b = random.randint(0, 5 - a)
        return a, "+", b, a + b
    if level == 2:                       # บวกในกรอบ 10
        a = random.randint(0, 9)
        b = random.randint(0, 10 - a)
        return a, "+", b, a + b
    if level == 3:                       # ลบในกรอบ 10
        a = random.randint(1, 10)
        b = random.randint(0, a)
        return a, "-", b, a - b
    # level 4+ — บวก/ลบสลับ
    if random.random() < 0.5:
        a = random.randint(0, 9)
        b = random.randint(0, 10 - a)
        return a, "+", b, a + b
    a = random.randint(1, 10)
    b = random.randint(0, a)
    return a, "-", b, a - b


# ─────────────────── helper วาดภาพ ───────────────────
def text(img, s, org, scale, color, thick=2, shadow=True):
    if shadow:
        cv2.putText(img, s, (org[0] + 2, org[1] + 2),
                    cv2.FONT_HERSHEY_DUPLEX, scale, (0, 0, 0), thick + 2, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_DUPLEX, scale, color, thick, cv2.LINE_AA)


def text_center(img, s, cy, scale, color, thick=3):
    (tw, _), _ = cv2.getTextSize(s, cv2.FONT_HERSHEY_DUPLEX, scale, thick)
    text(img, s, ((img.shape[1] - tw) // 2, cy), scale, color, thick)


def panel(img, x1, y1, x2, y2, color, alpha=0.45):
    """กล่องโปร่งแสง (semi-transparent) สำหรับ HUD"""
    overlay = img.copy()
    cv2.rectangle(overlay, (x1, y1), (x2, y2), color, -1)
    cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)


class Particle:
    """ดาว/วงกลมสำหรับเอฟเฟกต์ฉลอง"""
    def __init__(self, w, h):
        self.x = random.uniform(w * 0.2, w * 0.8)
        self.y = random.uniform(h * 0.2, h * 0.6)
        self.vx = random.uniform(-7, 7)
        self.vy = random.uniform(-12, -4)
        self.color = random.choice([YELLOW, GREEN, BLUE, PURPLE, WHITE])
        self.size = random.randint(8, 20)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.6           # แรงโน้มถ่วง
        self.size = max(0, self.size - 0.3)

    def draw(self, img):
        cv2.circle(img, (int(self.x), int(self.y)), int(self.size), self.color, -1)


# ─────────────────── เกมหลัก ───────────────────
def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
    if not cap.isOpened():
        print("❌ เปิดกล้องไม่ได้ — ตรวจสิทธิ์กล้อง/อุปกรณ์")
        return

    tracker = HandTracker(max_hands=2)

    # สถานะเกม
    score = 0
    streak = 0
    level = 1
    a, op, b, answer = make_problem(level)
    hold_start = None            # เวลาเริ่มชูคำตอบถูกค้าง
    celebrating_until = 0
    cheer = ""
    particles = []

    win = "Finger Math AR  -  BU1 Gamification"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)          # mirror — ธรรมชาติเหมือนส่องกระจก
        h, w = frame.shape[:2]

        results = tracker.process(frame)
        tracker.draw(frame, results)
        total, per_hand = tracker.count_fingers(results)

        now = time.time()
        celebrating = now < celebrating_until

        # ── แถบโจทย์ด้านบน ──
        panel(frame, 0, 0, w, 110, (40, 40, 40), 0.55)
        text(frame, f"Level {level}", (20, 45), 0.9, YELLOW, 2)
        text(frame, f"Score {score}", (20, 90), 0.9, GREEN, 2)
        text(frame, f"Streak {streak}", (230, 90), 0.9, BLUE, 2)
        text_center(frame, f"{a}  {op}  {b}  =  ?", 72, 2.0, WHITE, 4)

        # ── แถบล่าง: จำนวนนิ้วที่เห็น + นิ้วไหนถูกนับ (debug overlay) ──
        panel(frame, 0, h - 90, w, h, (40, 40, 40), 0.55)
        parts = []
        for lbl, c, states in per_hand:
            lit = "".join(L if s else "-"
                          for L, s in zip(HandTracker.FINGER_LABELS, states))
            parts.append(f"{lbl[0]}:{c}[{lit}]")
        hands_txt = "  ".join(parts) or "show your hands"
        text(frame, f"Fingers: {total}   {hands_txt}", (20, h - 35), 1.0, YELLOW, 2)
        text(frame, "Q quit   N skip   R reset", (w - 430, h - 35), 0.7, WHITE, 1)

        if celebrating:
            # ── โหมดฉลอง ──
            for p in particles:
                p.update()
                p.draw(frame)
            particles = [p for p in particles if p.size > 0 and p.y < h]
            text_center(frame, cheer, h // 2, 2.4, GREEN, 5)
            text_center(frame, f"{a} {op} {b} = {answer}", h // 2 + 70, 1.3, WHITE, 3)
        else:
            # ── โหมดเล่น: เช็คคำตอบ ──
            if total == answer and results.hand_landmarks:
                if hold_start is None:
                    hold_start = now
                held = now - hold_start
                # แถบความคืบหน้า "ค้างไว้"
                bar_w = int((w - 200) * min(held / HOLD_SECONDS, 1.0))
                cv2.rectangle(frame, (100, 130), (100 + bar_w, 155), GREEN, -1)
                cv2.rectangle(frame, (100, 130), (w - 100, 155), WHITE, 2)
                text(frame, "Hold it...", (w // 2 - 80, 200), 1.0, GREEN, 2)

                if held >= HOLD_SECONDS:
                    # ตอบถูก!
                    score += 1
                    streak += 1
                    cheer = random.choice(CHEERS)
                    celebrating_until = now + CELEBRATE_SECONDS
                    particles = [Particle(w, h) for _ in range(45)]
                    try:
                        print("\a", end="", flush=True)   # บีบเสียง (ถ้าระบบรองรับ)
                    except Exception:
                        pass
                    # เลเวลอัป
                    level = 1 + score // LEVEL_UP_EVERY
                    a, op, b, answer = make_problem(level)
                    hold_start = None
            else:
                hold_start = None
                if total != answer and results.hand_landmarks:
                    text(frame, "Try again!", (w // 2 - 90, 200), 1.0, RED, 2)

        cv2.imshow(win, frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):           # Q หรือ ESC
            break
        if key == ord("n"):                 # ข้ามข้อ
            streak = 0
            a, op, b, answer = make_problem(level)
            hold_start = None
        if key == ord("r"):                 # รีเซ็ต
            score = streak = 0
            level = 1
            a, op, b, answer = make_problem(level)
            hold_start = None
        if key == ord("d"):                 # dump landmark coords (debug/tuning)
            if results.hand_landmarks:
                for hi, hnd in enumerate(results.hand_landmarks):
                    coords = [(round(p.x, 3), round(p.y, 3)) for p in hnd]
                    print(f"[DUMP] hand{hi} count={per_hand[hi][1]} "
                          f"states={per_hand[hi][2]}\n  {coords}")
            else:
                print("[DUMP] no hand detected")

    tracker.close()
    cap.release()
    cv2.destroyAllWindows()
    print(f"\n🎮 จบเกม — คะแนนรวม {score} ข้อ  (ถึง Level {level})")


if __name__ == "__main__":
    main()
