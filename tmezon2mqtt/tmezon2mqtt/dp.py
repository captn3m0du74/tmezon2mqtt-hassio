"""
Décodage des Data Points (DP) poussés par le moniteur TMEZON.

Ces mappings viennent de l'observation réelle d'un moniteur IP TMEZON
(product_id d6m0i6jru5m3wmta, catégorie Tuya "sp", protocole 3.3).
Certains DP (ex. 231) ne figurent PAS dans le mapping cloud mais sont
poussés en local — c'est précisément ce qui nous intéresse.
"""

from __future__ import annotations

import base64
import json
import logging
from dataclasses import dataclass, field
from typing import Any

log = logging.getLogger("tmezon2mqtt.dp")

# --- Identifiants de DP observés ---------------------------------------------
DP_RING_EVENT = "231"       # {"cmd":1,"cc":1,"chs":[{"id":1,"n":"Door1"}]} -> appel/sonnerie
DP_DOORBELL_ACTIVE = "136"  # basic_osd/doorbell_active (string)
DP_SNAPSHOT_DOORBELL = "154"  # doorbell_pic : base64(URL S3) de la photo
DP_SNAPSHOT_MOTION = "115"  # movement_detect_pic : base64(URL S3)
DP_ALARM_MESSAGE = "185"    # alarm_message (string) -> mouvement/alarme
DP_INITIATIVE = "212"       # initiative_message (raw)

JPEG_MAGIC = b"\xff\xd8\xff"


@dataclass
class Events:
    """Résultat du décodage d'un lot de DP."""

    doorbell: bool = False
    motion: bool = False
    snapshot_payload: str | None = None   # base64 brut tel que reçu (DP 154/115)
    channel: str | None = None            # nom du canal de l'appel (ex. "Door1")
    raw: dict[str, Any] = field(default_factory=dict)

    def any(self) -> bool:
        return self.doorbell or self.motion or self.snapshot_payload is not None


def parse_dps(dps: dict[str, Any]) -> Events:
    """Transforme un dict de DP reçu en événements de haut niveau."""
    ev = Events(raw=dps)

    if DP_RING_EVENT in dps:
        ev.doorbell = True
        try:
            payload = json.loads(dps[DP_RING_EVENT])
            chans = payload.get("chs") or []
            if chans:
                ev.channel = chans[0].get("n")
        except (ValueError, TypeError, AttributeError):
            pass
        log.info("Sonnerie detectee (canal=%s)", ev.channel or "?")

    if dps.get(DP_DOORBELL_ACTIVE):
        ev.doorbell = True

    if dps.get(DP_ALARM_MESSAGE):
        ev.motion = True
        log.info("Mouvement / alarme detecte")

    for dp in (DP_SNAPSHOT_DOORBELL, DP_SNAPSHOT_MOTION):
        if dps.get(dp):
            ev.snapshot_payload = dps[dp]
            if dp == DP_SNAPSHOT_MOTION:
                ev.motion = True
            log.info("Snapshot recu (DP %s)", dp)

    return ev


def decode_snapshot_url(payload: str) -> str | None:
    """
    Le DP photo contient du base64. Décodé, c'est soit une URL (https://...
    sur le S3 de Tuya, valable ~60 s), soit directement des octets JPEG.
    Renvoie l'URL si c'en est une, sinon None (cas JPEG brut: voir decode_jpeg).
    """
    data = _b64(payload)
    if data is None:
        return None
    if data[:4] == b"http":
        return data.decode("utf-8", "ignore")
    return None


def decode_jpeg(payload: str) -> bytes | None:
    """Renvoie des octets JPEG si le DP les contient directement, sinon None."""
    data = _b64(payload)
    if data is not None and data[:3] == JPEG_MAGIC:
        return data
    return None


def _b64(payload: str) -> bytes | None:
    try:
        return base64.b64decode(payload)
    except (ValueError, TypeError):
        return None
