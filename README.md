# Intelligent Video Surveillance System

An AI-powered video surveillance system for industrial and enterprise use. Processes live camera feeds or uploaded video files to detect security events in real time — with fully configurable alarm rules per deployment.

## Features

- **Real-time Detection** — YOLOv8 detects people and objects frame by frame
- **Zone Intrusion Detection** — define restricted areas; unauthorized entry triggers an alarm
- **Crowd Monitoring** — alarm triggers when people count exceeds a configurable threshold
- **Abandoned Object Detection** — flags specific user-defined objects left unattended too long
- **Authorized Personnel Whitelist** — registered faces bypass zone intrusion alarms; logged as authorized entry instead
- **Fully Configurable** — every alarm rule, threshold, zone, and event name is set through the admin panel — no code changes needed per deployment
- **Multiple Video Sources** — supports uploaded video files, USB webcams, and RTSP/IP camera streams
- **Alarm Management** — active alarms panel with acknowledge/dismiss, full alarm history, event log
- **CSV Export** — download attendance and alarm records
- **Per-company Configuration** — all settings saved to `config.json`, making each deployment independently configurable

## Tech Stack

- **Backend:** Python, FastAPI, WebSockets, YOLOv8 (Ultralytics), DeepFace, OpenCV
- **Frontend:** Next.js, React, TypeScript
- **AI Models:** YOLOv8n for object detection, DeepFace for face recognition

## Running Locally

### Backend
```bash
cd backend
py -3.12 -m venv venv
venv\Scripts\activate
pip install fastapi uvicorn opencv-python ultralytics deepface tf-keras numpy pillow python-multipart python-dotenv
uvicorn main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000`

## How It Works

1. Admin configures alarm rules, restricted zones, and authorized personnel through the dashboard
2. A video source is selected — uploaded file, webcam, or RTSP camera URL
3. Each frame is processed by YOLOv8 to detect people and objects
4. Detected people in restricted zones are checked against the authorized faces database
5. Unauthorized entry, crowd limit exceeded, or abandoned objects trigger configurable alarms
6. All events and alarms are logged with timestamps for review and export

## Connecting a Real CCTV Camera

Enter your camera's RTSP URL in the Live Monitor tab:
rtsp://username:password@camera_ip:554/stream

Most Hikvision, Dahua, and other IP cameras support this format out of the box.

## Future Improvements

- Email and SMS notifications on alarm trigger
- Multi-camera dashboard (simultaneous feeds)
- Video clip saved on alarm for evidence
- PostgreSQL database for production-scale logging
- Docker deployment for easy industrial setup