import json
import os
from datetime import datetime

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

def load_config():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)

def save_config(config):
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)

def get_alarm_rules():
    config = load_config()
    return config.get("alarm_rules", {})

def get_restricted_zones():
    config = load_config()
    return config.get("restricted_zones", [])

def get_alarm_settings():
    config = load_config()
    return config.get("alarm_settings", {})

def get_detection_settings():
    config = load_config()
    return config.get("detection_settings", {})

def update_alarm_rules(new_rules):
    config = load_config()
    config["alarm_rules"].update(new_rules)
    save_config(config)
    return config["alarm_rules"]

def update_restricted_zones(zones):
    config = load_config()
    config["restricted_zones"] = zones
    save_config(config)
    return zones

def update_alarm_settings(settings):
    config = load_config()
    config["alarm_settings"].update(settings)
    save_config(config)
    return config["alarm_settings"]

def update_detection_settings(settings):
    config = load_config()
    config["detection_settings"].update(settings)
    save_config(config)
    return config["detection_settings"]

def update_company_name(name):
    config = load_config()
    config["company_name"] = name
    save_config(config)
    return name

def add_zone(zone):
    config = load_config()
    zone["id"] = len(config["restricted_zones"]) + 1
    config["restricted_zones"].append(zone)
    save_config(config)
    return zone

def delete_zone(zone_id):
    config = load_config()
    config["restricted_zones"] = [z for z in config["restricted_zones"] if z["id"] != zone_id]
    save_config(config)
    return True