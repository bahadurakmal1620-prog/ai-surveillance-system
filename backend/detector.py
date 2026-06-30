import cv2
import numpy as np
from ultralytics import YOLO
from deepface import DeepFace
from datetime import datetime
import os
from config_manager import load_config, get_restricted_zones, get_alarm_rules, get_detection_settings, get_alarm_settings
from alarm_manager import trigger_alarm, log_event

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUTHORIZED_FACES_DIR = os.path.join(BASE_DIR, "authorized_faces")

class SurveillanceDetector:
    def __init__(self):
        self.model = YOLO("yolov8n.pt")
        self.frame_count = 0
        self.object_tracker = {}
        self.alarm_cooldowns = {}
        self.recent_alarms = []

    def get_cooldown_key(self, alarm_type, zone_id=None):
        return f"{alarm_type}_{zone_id or 'global'}"

    def is_on_cooldown(self, key):
        settings = get_alarm_settings()
        cooldown_frames = settings.get("cooldown_seconds", 10) * 30
        last_frame = self.alarm_cooldowns.get(key, -9999)
        return (self.frame_count - last_frame) < cooldown_frames

    def set_cooldown(self, key):
        self.alarm_cooldowns[key] = self.frame_count

    def is_in_zone(self, cx, cy, zone, w, h):
        x1 = int(zone["x1"] * w)
        y1 = int(zone["y1"] * h)
        x2 = int(zone["x2"] * w)
        y2 = int(zone["y2"] * h)
        return x1 <= cx <= x2 and y1 <= cy <= y2

    def check_authorized(self, frame, x1, y1, x2, y2):
        config = load_config()
        detection_settings = get_detection_settings()

        if not detection_settings.get("face_recognition_enabled", True):
            return False, "Unknown"

        authorized_files = [f for f in os.listdir(AUTHORIZED_FACES_DIR) if f.endswith(".jpg")]
        if not authorized_files:
            return False, "Unknown"

        try:
            # Crop the face region from the frame
            face_crop = frame[max(0, y1):y2, max(0, x1):x2]
            if face_crop.size == 0:
                return False, "Unknown"

            temp_path = os.path.join(BASE_DIR, "temp_face.jpg")
            cv2.imwrite(temp_path, face_crop)

            for auth_file in authorized_files:
                auth_path = os.path.join(AUTHORIZED_FACES_DIR, auth_file)
                try:
                    result = DeepFace.verify(
                        img1_path=temp_path,
                        img2_path=auth_path,
                        enforce_detection=False
                    )
                    if result["verified"]:
                        person_name = auth_file.replace(".jpg", "").replace("_", " ")
                        if os.path.exists(temp_path):
                            os.remove(temp_path)
                        return True, person_name
                except:
                    continue

            if os.path.exists(temp_path):
                os.remove(temp_path)
            return False, "Unknown"

        except Exception as e:
            print(f"Face recognition error: {str(e)}")
            return False, "Unknown"

    def process_frame(self, frame):
        self.frame_count += 1
        h, w = frame.shape[:2]
        new_alarms = []

        config = load_config()
        rules = get_alarm_rules()
        zones = get_restricted_zones()
        detection_settings = get_detection_settings()
        confidence_threshold = detection_settings.get("confidence_threshold", 0.5)

        # Draw all restricted zones
        for zone in zones:
            if not zone.get("enabled", True):
                continue
            zx1 = int(zone["x1"] * w)
            zy1 = int(zone["y1"] * h)
            zx2 = int(zone["x2"] * w)
            zy2 = int(zone["y2"] * h)

            overlay = frame.copy()
            cv2.rectangle(overlay, (zx1, zy1), (zx2, zy2), (0, 0, 255), -1)
            cv2.addWeighted(overlay, 0.15, frame, 0.85, 0, frame)
            cv2.rectangle(frame, (zx1, zy1), (zx2, zy2), (0, 0, 255), 2)
            cv2.putText(frame, zone["name"], (zx1 + 5, zy1 + 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)

        # Run YOLOv8 detection
        results = self.model(frame, verbose=False)[0]
        boxes = results.boxes

        person_count = 0
        current_objects = {}

        for box in boxes:
            class_id = int(box.cls[0])
            class_name = self.model.names[class_id]
            confidence = float(box.conf[0])

            if confidence < confidence_threshold:
                continue

            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            color = (0, 255, 0)
            label = f"{class_name} {confidence:.2f}"

            if class_name == "person":
                person_count += 1

                # Check each restricted zone
                if rules.get("zone_intrusion", {}).get("enabled", False):
                    for zone in zones:
                        if not zone.get("enabled", True):
                            continue
                        if self.is_in_zone(cx, cy, zone, w, h):
                            cooldown_key = self.get_cooldown_key("zone_intrusion", zone["id"])

                            # Check if authorized
                            is_authorized, person_name = self.check_authorized(frame, x1, y1, x2, y2)

                            if is_authorized:
                                color = (0, 255, 0)
                                label = f"AUTHORIZED: {person_name}"
                                log_event(
                                    "Authorized Entry",
                                    f"{person_name} entered {zone['name']}",
                                    "low",
                                    self.frame_count
                                )
                            else:
                                color = (0, 0, 255)
                                label = "UNAUTHORIZED"
                                if not self.is_on_cooldown(cooldown_key):
                                    alarm_name = rules["zone_intrusion"].get("custom_name", "Unauthorized Zone Entry")
                                    severity = rules["zone_intrusion"].get("severity", "high")
                                    alarm = trigger_alarm(
                                        alarm_name,
                                        f"Unauthorized person detected in {zone['name']}",
                                        severity,
                                        self.frame_count,
                                        zone_name=zone["name"]
                                    )
                                    new_alarms.append(alarm)
                                    self.set_cooldown(cooldown_key)

            else:
                # Track non-person objects for abandoned detection
                obj_key = f"{class_name}_{x1 // 50}_{y1 // 50}"
                prev_frames = self.object_tracker.get(obj_key, {}).get("frames_stationary", 0)
                current_objects[obj_key] = {
                    "class": class_name,
                    "position": (cx, cy),
                    "frames_stationary": prev_frames + 1
                }

                abandoned_threshold = rules.get("abandoned_object", {}).get("stationary_frames", 30)
                if rules.get("abandoned_object", {}).get("enabled", False):
                    if current_objects[obj_key]["frames_stationary"] > abandoned_threshold:
                        color = (0, 165, 255)
                        label = f"ABANDONED {class_name}"
                        cooldown_key = self.get_cooldown_key("abandoned_object")
                        if not self.is_on_cooldown(cooldown_key):
                            alarm_name = rules["abandoned_object"].get("custom_name", "Abandoned Object Detected")
                            severity = rules["abandoned_object"].get("severity", "medium")
                            alarm = trigger_alarm(
                                alarm_name,
                                f"Stationary {class_name} for {current_objects[obj_key]['frames_stationary']} frames",
                                severity,
                                self.frame_count
                            )
                            new_alarms.append(alarm)
                            self.set_cooldown(cooldown_key)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        self.object_tracker = current_objects

        # Crowd detection
        crowd_rule = rules.get("crowd_detection", {})
        if crowd_rule.get("enabled", False):
            threshold = crowd_rule.get("threshold", 3)
            if person_count > threshold:
                cv2.putText(frame, f"CROWD ALERT: {person_count} people",
                            (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                cooldown_key = self.get_cooldown_key("crowd_detection")
                if not self.is_on_cooldown(cooldown_key):
                    alarm_name = crowd_rule.get("custom_name", "Crowd Limit Exceeded")
                    severity = crowd_rule.get("severity", "high")
                    alarm = trigger_alarm(
                        alarm_name,
                        f"{person_count} people detected — limit is {threshold}",
                        severity,
                        self.frame_count
                    )
                    new_alarms.append(alarm)
                    self.set_cooldown(cooldown_key)

        # Draw alarm overlay if active alarms exist
        if new_alarms:
            alarm_overlay = frame.copy()
            cv2.rectangle(alarm_overlay, (0, 0), (w, h), (0, 0, 255), -1)
            cv2.addWeighted(alarm_overlay, 0.1, frame, 0.9, 0, frame)
            cv2.putText(frame, "ALARM TRIGGERED", (w // 2 - 150, h // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255), 3)

        # Draw stats
        cv2.putText(frame, f"People: {person_count}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, f"Frame: {self.frame_count}", (10, h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        return frame, new_alarms, {
            "person_count": person_count,
            "total_detections": len(boxes),
            "frame": self.frame_count
        }