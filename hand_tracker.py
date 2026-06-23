"""
hand_tracker.py — MediaPipe Tasks API wrapper สำหรับเกม Finger Math
──────────────────────────────────────────────────────────────────
หน้าที่: ตรวจจับมือ (สูงสุด 2 มือ) + นับจำนวนนิ้วที่ชูขึ้น (0–10)

ใช้ MediaPipe **Tasks API** (HandLandmarker) — เพราะ mediapipe 0.10.30+
ตัด legacy `mp.solutions.hands` ออกแล้ว
ต้องมีไฟล์โมเดล `hand_landmarker.task` อยู่ในโฟลเดอร์เดียวกัน

[💻 Cap (Developer, BU1)] — BU1 Gamification prototype
"""

import math
import os

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker,
    HandLandmarkerOptions,
    RunningMode,
)

MODEL_PATH = os.path.join(os.path.dirname(__file__), "hand_landmarker.task")

# โครงสร้างเส้นเชื่อม 21 จุดของมือ (วาดเอง เพราะ Tasks API ไม่มี drawing_utils)
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),            # นิ้วโป้ง
    (0, 5), (5, 6), (6, 7), (7, 8),            # นิ้วชี้
    (5, 9), (9, 10), (10, 11), (11, 12),       # นิ้วกลาง
    (9, 13), (13, 14), (14, 15), (15, 16),     # นิ้วนาง
    (13, 17), (17, 18), (18, 19), (19, 20),    # นิ้วก้อย
    (0, 17),                                   # ฐานฝ่ามือ
]


class HandTracker:
    """ห่อ MediaPipe HandLandmarker (Tasks API) + ตรรกะนับนิ้ว — reuse ได้"""

    def __init__(self, max_hands=2, detection_conf=0.7, tracking_conf=0.6):
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                f"ไม่พบโมเดล: {MODEL_PATH}\n"
                "ดาวน์โหลดด้วย:\n"
                "  curl -sSL -o hand_landmarker.task "
                "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
                "hand_landmarker/float16/1/hand_landmarker.task"
            )
        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=detection_conf,
            min_tracking_confidence=tracking_conf,
        )
        self.landmarker = HandLandmarker.create_from_options(options)
        self._frame_idx = 0

    def process(self, frame_bgr):
        """รับ frame (BGR จาก OpenCV) → คืน HandLandmarkerResult"""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        # VIDEO mode ต้องการ timestamp (ms) ที่เพิ่มขึ้นเรื่อยๆ
        self._frame_idx += 1
        ts_ms = int(self._frame_idx * 1000 / 30)
        return self.landmarker.detect_for_video(mp_image, ts_ms)

    def draw(self, frame_bgr, result):
        """วาดโครงกระดูกมือซ้อนบน frame (ส่วน AR overlay)"""
        h, w = frame_bgr.shape[:2]
        for hand in result.hand_landmarks:
            pts = [(int(lm.x * w), int(lm.y * h)) for lm in hand]
            for a, b in HAND_CONNECTIONS:
                cv2.line(frame_bgr, pts[a], pts[b], (255, 255, 255), 2, cv2.LINE_AA)
            for p in pts:
                cv2.circle(frame_bgr, p, 5, (60, 220, 255), -1, cv2.LINE_AA)

    FINGER_LABELS = ["T", "I", "M", "R", "P"]   # Thumb Index Middle Ring Pinky

    def count_fingers(self, result):
        """
        นับนิ้วรวมทั้งหมด
        คืน (total, per_hand) — total = 0..10
        per_hand = [(label, count, states), ...]  states = [bool x5] = นิ้วไหนกางบ้าง
        """
        total = 0
        per_hand = []
        if not result.hand_landmarks:
            return 0, per_hand

        for idx, hand in enumerate(result.hand_landmarks):
            label = "Right"
            if idx < len(result.handedness) and result.handedness[idx]:
                label = result.handedness[idx][0].category_name
            states = self._finger_states(hand)
            count = sum(states)
            per_hand.append((label, count, states))
            total += count
        return total, per_hand

    @staticmethod
    def _finger_states(lm):
        """คืน [thumb, index, middle, ring, pinky] = นิ้วไหน 'กางออก' (True/False)"""
        def dist(a, b):
            return math.hypot(a.x - b.x, a.y - b.y)

        wrist = lm[0]
        states = []

        # นิ้วโป้ง (robust, ไม่พึ่ง label): วัด "ทิศทาง" ไม่ใช่ "ระยะ"
        # ทิศออกนอกฝ่ามือฝั่งโป้ง = จากโคนก้อย(17) → โคนชี้(5) แล้วเลยออกไป
        # โป้งกางจริง → ปลายโป้ง(4) เลยโคนชี้ออกไปด้านนอก (projection เป็นบวก)
        # โป้งพับพาดฝ่ามือ → ปลายโป้งชี้เข้าหาฝ่ามือ (projection เป็นลบ) → ไม่นับ
        dx, dy = lm[5].x - lm[17].x, lm[5].y - lm[17].y      # ทิศ + scale = ความกว้างฝ่ามือ
        palm_w = math.hypot(dx, dy) or 1e-6
        proj = ((lm[4].x - lm[5].x) * dx + (lm[4].y - lm[5].y) * dy) / palm_w
        states.append(proj / palm_w > 0.3)

        # ชี้/กลาง/นาง/ก้อย: ต้องผ่าน 2 เงื่อนไขพร้อมกัน เพื่อลด false positive
        #   (1) ปลายนิ้วสูงกว่าข้อ PIP   (2) ปลายนิ้วไกลจากข้อมือกว่าข้อ PIP
        # นิ้วที่งอเข้า (เช่นนิ้วนางตอนชู V) จะตกเงื่อนไข (2) → ไม่ถูกนับเกิน
        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18)):
            up = lm[tip].y < lm[pip].y and dist(lm[tip], wrist) > dist(lm[pip], wrist)
            states.append(up)
        return states

    @classmethod
    def _count_one_hand(cls, lm, label=None):
        """นับนิ้วของมือเดียว (ใช้ใน unit test) — lm = list ของ 21 landmarks"""
        return sum(cls._finger_states(lm))

    def close(self):
        self.landmarker.close()
