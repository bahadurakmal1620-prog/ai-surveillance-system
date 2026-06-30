import json
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ALARMS_FILE = os.path.join(BASE_DIR, "logs", "alarms.json")
EVENTS_FILE = os.path.join(BASE_DIR, "logs", "events.json")

# Create logs folder and files if they don't exist
os.makedirs(os.path.join(BASE_DIR, "logs"), exist_ok=True)

if not os.path.exists(ALARMS_FILE):
    with open(ALARMS_FILE, "w") as f:
        json.dump([], f)

if not os.path.exists(EVENTS_FILE):
    with open(EVENTS_FILE, "w") as f:
        json.dump([], f)


def load_alarms():
    with open(ALARMS_FILE, "r") as f:
        return json.load(f)

def save_alarms(alarms):
    with open(ALARMS_FILE, "w") as f:
        json.dump(alarms, f, indent=2)

def load_events():
    with open(EVENTS_FILE, "r") as f:
        return json.load(f)

def save_events(events):
    with open(EVENTS_FILE, "w") as f:
        json.dump(events, f, indent=2)


def trigger_alarm(alarm_type, description, severity, frame_number, zone_name=None, person_name=None):
    alarms = load_alarms()
    alarm = {
        "id": len(alarms) + 1,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type": alarm_type,
        "description": description,
        "severity": severity,
        "frame": frame_number,
        "zone_name": zone_name,
        "person_name": person_name,
        "acknowledged": False
    }
    alarms.append(alarm)
    save_alarms(alarms)
    print(f"ALARM [{severity.upper()}]: {alarm_type} — {description}")
    return alarm


def log_event(event_type, description, severity, frame_number, extra=None):
    events = load_events()
    event = {
        "id": len(events) + 1,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "type": event_type,
        "description": description,
        "severity": severity,
        "frame": frame_number,
        "extra": extra or {}
    }
    events.append(event)
    save_events(events)
    return event


def acknowledge_alarm(alarm_id):
    alarms = load_alarms()
    for alarm in alarms:
        if alarm["id"] == alarm_id:
            alarm["acknowledged"] = True
            alarm["acknowledged_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            break
    save_alarms(alarms)
    return True


def acknowledge_all_alarms():
    alarms = load_alarms()
    for alarm in alarms:
        if not alarm["acknowledged"]:
            alarm["acknowledged"] = True
            alarm["acknowledged_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_alarms(alarms)
    return True


def get_active_alarms():
    alarms = load_alarms()
    return [a for a in alarms if not a["acknowledged"]]


def get_all_alarms():
    return load_alarms()


def get_all_events():
    return load_events()


def clear_all_logs():
    save_alarms([])
    save_events([])
    return True