from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import cv2
import numpy as np
import base64
import json
import os
import asyncio
import shutil
from datetime import datetime
from detector import SurveillanceDetector
from config_manager import (
    load_config, save_config, update_alarm_rules,
    update_restricted_zones, update_alarm_settings,
    update_detection_settings, update_company_name,
    add_zone, delete_zone
)
from alarm_manager import (
    get_active_alarms, get_all_alarms, get_all_events,
    acknowledge_alarm, acknowledge_all_alarms, clear_all_logs
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
AUTHORIZED_FACES_DIR = os.path.join(BASE_DIR, "authorized_faces")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(AUTHORIZED_FACES_DIR, exist_ok=True)

detector = SurveillanceDetector()

def frame_to_base64(frame):
    _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
    return base64.b64encode(buffer).decode("utf-8")

@app.get("/")
def root():
    return {"message": "AI Surveillance System is running"}

@app.post("/upload-video")
async def upload_video(file: UploadFile = File(...)):
    try:
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        return {"success": True, "message": f"Video uploaded: {file.filename}", "filename": file.filename}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.websocket("/ws/process-video/{filename}")
async def process_video_websocket(websocket: WebSocket, filename: str):
    await websocket.accept()
    file_path = os.path.join(UPLOAD_DIR, filename)

    if not os.path.exists(file_path):
        await websocket.send_text(json.dumps({"error": "Video file not found"}))
        await websocket.close()
        return

    cap = cv2.VideoCapture(file_path)
    if not cap.isOpened():
        await websocket.send_text(json.dumps({"error": "Could not open video"}))
        await websocket.close()
        return

    detector.__init__()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                await websocket.send_text(json.dumps({"status": "completed"}))
                break

            processed_frame, new_alarms, stats = detector.process_frame(frame)
            frame_b64 = frame_to_base64(processed_frame)

            payload = {
                "status": "processing",
                "frame": frame_b64,
                "stats": stats,
                "new_alarms": new_alarms
            }

            await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(0.033)

    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"WebSocket error: {str(e)}")
        try:
            await websocket.send_text(json.dumps({"error": str(e)}))
        except:
            pass
    finally:
        cap.release()

@app.websocket("/ws/live-camera")
async def live_camera_websocket(websocket: WebSocket, source: str = "0"):
    await websocket.accept()

    try:
        camera_source = int(source)
    except ValueError:
        camera_source = source

    cap = cv2.VideoCapture(camera_source)

    if not cap.isOpened():
        await websocket.send_text(json.dumps({
            "error": f"Could not open camera source: {source}. Check your camera connection or RTSP URL."
        }))
        await websocket.close()
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    detector.__init__()
    print(f"Live camera started: {source}")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                await websocket.send_text(json.dumps({"error": "Camera feed lost"}))
                break

            processed_frame, new_alarms, stats = detector.process_frame(frame)
            frame_b64 = frame_to_base64(processed_frame)

            payload = {
                "status": "processing",
                "frame": frame_b64,
                "stats": stats,
                "new_alarms": new_alarms
            }

            await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(0.033)

    except WebSocketDisconnect:
        print("Client disconnected from live camera")
    except Exception as e:
        print(f"Live camera error: {str(e)}")
        try:
            await websocket.send_text(json.dumps({"error": str(e)}))
        except:
            pass
    finally:
        cap.release()
        print("Camera released")

@app.get("/cameras/available")
def check_cameras():
    available = []
    for i in range(5):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            available.append({"index": i, "label": f"Camera {i}"})
            cap.release()
    return {"cameras": available}

@app.get("/alarms/active")
def get_active():
    return {"alarms": get_active_alarms()}

@app.get("/alarms/all")
def get_all():
    return {"alarms": get_all_alarms()}

@app.post("/alarms/acknowledge/{alarm_id}")
def ack_alarm(alarm_id: int):
    acknowledge_alarm(alarm_id)
    return {"success": True}

@app.post("/alarms/acknowledge-all")
def ack_all():
    acknowledge_all_alarms()
    return {"success": True}

@app.delete("/alarms/clear")
def clear_alarms():
    clear_all_logs()
    return {"success": True}

@app.get("/events")
def get_events():
    return {"events": get_all_events()}

@app.post("/personnel/register")
async def register_personnel(name: str, file: UploadFile = File(...)):
    try:
        safe_name = name.replace(" ", "_")
        file_path = os.path.join(AUTHORIZED_FACES_DIR, f"{safe_name}.jpg")
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        return {"success": True, "message": f"{name} registered as authorized personnel"}
    except Exception as e:
        return {"success": False, "message": str(e)}

@app.get("/personnel/list")
def list_personnel():
    people = []
    for f in os.listdir(AUTHORIZED_FACES_DIR):
        if f.endswith(".jpg"):
            people.append(f.replace(".jpg", "").replace("_", " "))
    return {"personnel": people}

@app.delete("/personnel/remove/{name}")
def remove_personnel(name: str):
    safe_name = name.replace(" ", "_")
    file_path = os.path.join(AUTHORIZED_FACES_DIR, f"{safe_name}.jpg")
    if os.path.exists(file_path):
        os.remove(file_path)
        return {"success": True, "message": f"{name} removed"}
    return {"success": False, "message": "Person not found"}

@app.get("/config")
def get_config():
    return load_config()

@app.post("/config/company-name")
async def set_company_name(data: dict):
    update_company_name(data["name"])
    return {"success": True}

@app.post("/config/alarm-rules")
async def set_alarm_rules(rules: dict):
    update_alarm_rules(rules)
    return {"success": True, "rules": rules}

@app.post("/config/alarm-settings")
async def set_alarm_settings(settings: dict):
    update_alarm_settings(settings)
    return {"success": True}

@app.post("/config/detection-settings")
async def set_detection_settings(settings: dict):
    update_detection_settings(settings)
    return {"success": True}

@app.post("/config/zones")
async def set_zones(data: dict):
    update_restricted_zones(data["zones"])
    return {"success": True}

@app.post("/config/zones/add")
async def add_new_zone(zone: dict):
    new_zone = add_zone(zone)
    return {"success": True, "zone": new_zone}

@app.delete("/config/zones/{zone_id}")
def remove_zone(zone_id: int):
    delete_zone(zone_id)
    return {"success": True}

@app.get("/status")
def get_status():
    config = load_config()
    return {
        "status": "running",
        "company": config.get("company_name", ""),
        "total_zones": len(config.get("restricted_zones", [])),
        "active_alarms": len(get_active_alarms()),
        "total_alarms": len(get_all_alarms()),
        "total_events": len(get_all_events()),
        "frame_count": detector.frame_count
    }