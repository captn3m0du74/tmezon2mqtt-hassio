"""
Publication MQTT + auto-discovery Home Assistant.

Crée trois entités rattachées à un même "device" HA :
  - binary_sensor sonnerie  (payload_on/off, auto-off)
  - binary_sensor mouvement (device_class motion, auto-off)
  - camera snapshot         (octets JPEG publies sur un topic, retain)
"""

from __future__ import annotations

import json
import logging
import threading

import paho.mqtt.client as mqtt

log = logging.getLogger("tmezon2mqtt.mqtt")

ON = "ON"
OFF = "OFF"


def _new_client(client_id: str) -> mqtt.Client:
    # Compatible paho-mqtt 1.x et 2.x
    try:
        return mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
            client_id=client_id,
        )
    except (AttributeError, TypeError):
        return mqtt.Client(client_id=client_id)


class MqttBridge:
    def __init__(self, cfg: dict):
        m = cfg["mqtt"]
        self.base = m.get("base_topic", "tmezon2mqtt").rstrip("/")
        self.disc = m.get("discovery_prefix", "homeassistant").rstrip("/")
        self.node = m.get("node_id", "tmezon")
        self.doorbell_reset = int(cfg.get("doorbell", {}).get("reset_after", 20))
        self.motion_reset = int(cfg.get("motion", {}).get("reset_after", 30))

        self._timers: dict[str, threading.Timer] = {}
        self._lock = threading.Lock()

        self.avail_topic = f"{self.base}/availability"
        self.client = _new_client(f"tmezon2mqtt-{self.node}")
        if m.get("username"):
            self.client.username_pw_set(m["username"], m.get("password"))
        self.client.will_set(self.avail_topic, "offline", retain=True)
        self.client.on_connect = self._on_connect

        self._host = m.get("host", "127.0.0.1")
        self._port = int(m.get("port", 1883))

    # --- connexion -----------------------------------------------------------
    def connect(self):
        log.info("Connexion MQTT %s:%s", self._host, self._port)
        # connect_async + reconnexion auto : ne crashe pas si le broker
        # n'est pas (encore) joignable, il retente en tache de fond.
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.connect_async(self._host, self._port, keepalive=60)
        self.client.loop_start()

    def stop(self):
        with self._lock:
            for t in self._timers.values():
                t.cancel()
        self.client.publish(self.avail_topic, "offline", retain=True)
        self.client.loop_stop()
        self.client.disconnect()

    def _on_connect(self, client, userdata, flags, rc):
        if rc != 0:
            log.error("Echec connexion MQTT (rc=%s)", rc)
            return
        log.info("MQTT connecte")
        client.publish(self.avail_topic, "online", retain=True)
        self._publish_discovery()
        # etat initial
        self._set("doorbell", OFF)
        self._set("motion", OFF)

    # --- discovery -----------------------------------------------------------
    def _device_block(self) -> dict:
        return {
            "identifiers": [f"tmezon_{self.node}"],
            "name": "Interphone TMEZON",
            "manufacturer": "TMEZON",
            "model": "IP Monitor (Tuya, local)",
            "sw_version": "tmezon2mqtt",
        }

    def _publish_discovery(self):
        dev = self._device_block()
        avail = [{"topic": self.avail_topic}]

        doorbell = {
            "name": "Sonnerie",
            "unique_id": f"tmezon_{self.node}_doorbell",
            "state_topic": f"{self.base}/doorbell/state",
            "payload_on": ON,
            "payload_off": OFF,
            "device_class": "occupancy",
            "icon": "mdi:doorbell-video",
            "availability": avail,
            "device": dev,
        }
        motion = {
            "name": "Mouvement",
            "unique_id": f"tmezon_{self.node}_motion",
            "state_topic": f"{self.base}/motion/state",
            "payload_on": ON,
            "payload_off": OFF,
            "device_class": "motion",
            "availability": avail,
            "device": dev,
        }
        camera = {
            "name": "Dernier visiteur",
            "unique_id": f"tmezon_{self.node}_snapshot",
            "topic": f"{self.base}/snapshot",
            "availability": avail,
            "device": dev,
        }

        self._cfg("binary_sensor", "doorbell", doorbell)
        self._cfg("binary_sensor", "motion", motion)
        self._cfg("camera", "snapshot", camera)

    def _cfg(self, component: str, obj: str, payload: dict):
        topic = f"{self.disc}/{component}/{self.node}/{obj}/config"
        self.client.publish(topic, json.dumps(payload), retain=True)

    # --- etats ---------------------------------------------------------------
    def _set(self, name: str, value: str):
        # retain=True : l'etat (OFF au repos) survit a un redemarrage de HA,
        # donc pas de 'unknown' au boot.
        self.client.publish(f"{self.base}/{name}/state", value, retain=True)

    def trigger(self, name: str):
        """Passe un capteur a ON puis le remet a OFF apres un delai."""
        reset = self.doorbell_reset if name == "doorbell" else self.motion_reset
        self._set(name, ON)
        with self._lock:
            old = self._timers.get(name)
            if old:
                old.cancel()
            t = threading.Timer(reset, lambda: self._set(name, OFF))
            t.daemon = True
            self._timers[name] = t
            t.start()

    def publish_snapshot(self, jpeg: bytes):
        self.client.publish(f"{self.base}/snapshot", jpeg, retain=True)
        log.info("Snapshot publie (%d octets)", len(jpeg))
