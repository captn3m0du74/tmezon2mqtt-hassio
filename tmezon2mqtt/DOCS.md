# TMEZON to MQTT

Pont local entre un moniteur d'interphone **TMEZON** (Tuya, protocole 3.3) et
Home Assistant, via MQTT auto-discovery. Sonnerie + mouvement + snapshot,
sans passer par le cloud Tuya pour la logique.

## Installation (add-on local)

1. Copie le dossier `tmezon2mqtt/` dans le répertoire `/addons/` de ton HA
   (via l'add-on **File Explorer** ou le partage Samba).
2. **Paramètres → Modules complémentaires → Boutique → ⋮ → Vérifier les mises à jour**.
3. L'add-on **TMEZON to MQTT** apparaît dans la section *Local* → **Installer**.

## Configuration

| Option | Description |
|---|---|
| `device_id` | Device ID du moniteur (ex. `bfbdb40f92f95c375cgr3j`) |
| `ip` | IP du moniteur sur le LAN (ex. `192.168.10.225`) |
| `local_key` | `local_key` Tuya (via `tinytuya wizard`) |
| `snapshot` | `true` = photo du visiteur (via S3 Tuya, ~60 s) ; `false` = 100 % local |

Le broker MQTT (Mosquitto) est récupéré **automatiquement** — rien à saisir.

## Résultat

Un device **Interphone TMEZON** avec :
- `binary_sensor` sonnerie
- `binary_sensor` mouvement
- `camera` dernier visiteur

La vidéo live n'est pas disponible en local sur ce matériel (flux P2P cloud).
