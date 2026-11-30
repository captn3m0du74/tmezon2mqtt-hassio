#!/usr/bin/env python3
"""
Bootstrap de l'add-on Home Assistant.

Lit les options (/data/options.json), recupere le broker MQTT via l'API
Supervisor (service mqtt), pose les variables d'environnement puis lance
tmezon2mqtt. Pas de dependance a bashio : base Python standard.
"""

import json
import os
import sys
import urllib.request

OPTIONS = "/data/options.json"
SUPERVISOR_MQTT = "http://supervisor/services/mqtt"


def load_options() -> dict:
    try:
        with open(OPTIONS, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):
        return {}


def mqtt_from_supervisor() -> dict:
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        return {}
    req = urllib.request.Request(
        SUPERVISOR_MQTT, headers={"Authorization": f"Bearer {token}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.load(resp).get("data", {})
    except Exception as exc:  # noqa: BLE001
        print(f"[hassio_run] MQTT via Supervisor indisponible: {exc}", file=sys.stderr)
        return {}


def main():
    opt = load_options()
    os.environ["TMEZON_DEVICE_ID"] = str(opt.get("device_id", ""))
    os.environ["TMEZON_IP"] = str(opt.get("ip", ""))
    os.environ["TMEZON_LOCAL_KEY"] = str(opt.get("local_key", ""))
    os.environ["TMEZON_SNAPSHOT"] = "true" if opt.get("snapshot", True) else "false"

    mqtt = mqtt_from_supervisor()
    if mqtt:
        os.environ["MQTT_HOST"] = str(mqtt.get("host", ""))
        os.environ["MQTT_PORT"] = str(mqtt.get("port", 1883))
        if mqtt.get("username"):
            os.environ["MQTT_USERNAME"] = str(mqtt["username"])
        if mqtt.get("password"):
            os.environ["MQTT_PASSWORD"] = str(mqtt["password"])
        print(f"[hassio_run] Broker MQTT: {mqtt.get('host')}:{mqtt.get('port')}")
    else:
        print("[hassio_run] Pas de broker MQTT auto-decouvert — verifie Mosquitto.",
              file=sys.stderr)

    from tmezon2mqtt.__main__ import main as run_main
    run_main()


if __name__ == "__main__":
    main()
