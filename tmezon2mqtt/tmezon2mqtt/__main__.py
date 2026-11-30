"""
tmezon2mqtt — point d'entree.

Ecoute le moniteur TMEZON (Tuya 3.3) sur le LAN et republie
sonnerie / mouvement / snapshot vers Home Assistant via MQTT.

La DETECTION (sonnerie, mouvement) est 100% locale.
Le SNAPSHOT est hebergé sur le S3 de Tuya (URL ~60 s) : il peut etre
desactive pour un fonctionnement sans aucun appel cloud (snapshot.enabled: false).
La video live n'est pas disponible en local sur ce materiel.
"""

from __future__ import annotations

import logging
import os
import signal
import sys
import threading
import time

import requests
import tinytuya
import yaml

from .dp import decode_jpeg, decode_snapshot_url, parse_dps
from .mqttbridge import MqttBridge

log = logging.getLogger("tmezon2mqtt")

stop_event = threading.Event()


def load_config(path: str) -> dict:
    cfg: dict = {}
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh) or {}
    # surcharges par variables d'environnement (pratique en Docker)
    dev = cfg.setdefault("device", {})
    dev["id"] = os.getenv("TMEZON_DEVICE_ID", dev.get("id"))
    dev["ip"] = os.getenv("TMEZON_IP", dev.get("ip"))
    dev["local_key"] = os.getenv("TMEZON_LOCAL_KEY", dev.get("local_key"))
    m = cfg.setdefault("mqtt", {})
    m["host"] = os.getenv("MQTT_HOST", m.get("host", "127.0.0.1"))
    m["port"] = int(os.getenv("MQTT_PORT", m.get("port", 1883)))
    if os.getenv("MQTT_USERNAME"):
        m["username"] = os.getenv("MQTT_USERNAME")
    if os.getenv("MQTT_PASSWORD"):
        m["password"] = os.getenv("MQTT_PASSWORD")
    if os.getenv("TMEZON_SNAPSHOT") is not None:
        snap = cfg.setdefault("snapshot", {})
        snap["enabled"] = os.getenv("TMEZON_SNAPSHOT", "true").lower() == "true"
    for key in ("id", "ip", "local_key"):
        if not dev.get(key):
            raise SystemExit(f"Config incomplete : device.{key} manquant")
    return cfg


def fetch_snapshot(payload: str, timeout: int = 10) -> bytes | None:
    """Recupere les octets JPEG a partir du DP photo (URL S3 ou JPEG brut)."""
    jpeg = decode_jpeg(payload)
    if jpeg:
        return jpeg
    url = decode_snapshot_url(payload)
    if not url:
        return None
    try:
        r = requests.get(url, timeout=timeout)
        if r.ok and r.content[:3] == b"\xff\xd8\xff":
            return r.content
        log.warning("Snapshot : reponse inattendue (%s)", r.status_code)
    except requests.RequestException as exc:
        log.warning("Snapshot : telechargement echoue (%s)", exc)
    return None


def run(cfg: dict):
    bridge = MqttBridge(cfg)
    bridge.connect()

    snap_enabled = cfg.get("snapshot", {}).get("enabled", True)
    dev_cfg = cfg["device"]
    retry_delay = 5

    while not stop_event.is_set():
        try:
            dev = tinytuya.Device(
                dev_cfg["id"], dev_cfg["ip"], dev_cfg["local_key"],
                version=float(dev_cfg.get("version", 3.3)),
            )
            dev.set_socketPersistent(True)
            dev.set_socketTimeout(int(dev_cfg.get("timeout", 10)))
            log.info("Ecoute du moniteur %s ...", dev_cfg["ip"])
            dev.status(nowait=True)  # reveille la session push

            last_hb = 0.0
            while not stop_event.is_set():
                data = dev.receive()
                if isinstance(data, dict) and "dps" in data:
                    _handle(parse_dps(data["dps"]), bridge, snap_enabled)
                now = time.time()
                if now - last_hb > 9:
                    dev.heartbeat(nowait=True)
                    last_hb = now
        except Exception as exc:  # noqa: BLE001 - on veut survivre a tout
            if stop_event.is_set():
                break
            log.error("Erreur listener (%s) - reconnexion dans %ss", exc, retry_delay)
            stop_event.wait(retry_delay)

    bridge.stop()
    log.info("Arret propre.")


def _handle(ev, bridge: MqttBridge, snap_enabled: bool):
    if not ev.any():
        return
    if ev.doorbell:
        bridge.trigger("doorbell")
    if ev.motion:
        bridge.trigger("motion")
    if ev.snapshot_payload and snap_enabled:
        jpeg = fetch_snapshot(ev.snapshot_payload)
        if jpeg:
            bridge.publish_snapshot(jpeg)


def main():
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    cfg_path = sys.argv[1] if len(sys.argv) > 1 else os.getenv("TMEZON_CONFIG", "config.yaml")
    cfg = load_config(cfg_path)

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop_event.set())

    run(cfg)


if __name__ == "__main__":
    main()
