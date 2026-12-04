import yaml, sys, requests, json
import logging
import time
from pathlib import Path

logger = logging.getLogger(__name__)

def load_config():
    chemin = Path.home()/".config"/"velo"/"config.yaml"
    try:
        with open(chemin, encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logger.critical("configuration introuvable : %s. Lancez velo init.", chemin)
        sys.exit(1)
    except yaml.YAMLError as e:
        logger.critical("config.yaml illisible : %s", e)
        sys.exit(1)

config = load_config()
status_url = config["network"]["gbfs_url"]
stations_file = Path(config["data"]["folder"])/"vlille"/"station_information.json"

def fetch_station_status(gbfs_url=None):
    if gbfs_url is None:
        gbfs_url = load_config()["network"]["gbfs_url"]
    logger.debug("Téléchargement de %s", gbfs_url)
    infos = requests.get(gbfs_url, timeout=10).json()
    for feed in infos["data"]["en"]["feeds"]:
        if feed["name"] == "station_status":
            payload = requests.get(feed["url"], timeout=10).json()
            logger.debug("station_status reçu : %d stations, last_updated=%s",
                         len(payload["data"]["stations"]), payload["last_updated"])
            return payload["last_updated"], payload["data"]["stations"]
    raise ValueError("Flux 'station_status' introuvable")


def get_stations_status():
    _, stations = fetch_station_status()
    return {str(st["station_id"]): st for st in stations}

def get_stations_info():
    stations = {}
    try:
        with open(stations_file, "r", encoding="utf-8") as f:
            stations = json.load(f)["data"]["stations"]
            logger.debug("%d stations lues dans %s", len(stations), stations_file)
            return {str(st["station_id"]) : st for st in stations}
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning("liste des stations indisponible (%s) : lancez velo refresh.", e)
    return stations

def verifier_fraicheur():
    """Avertit si les fichiers qui changent rarement sont absents ou trop anciens."""
    max_jours = config.get("refresh", {}).get("max_age_days", 7)
    dossier = Path(config["data"]["folder"])/"vlille"
    for nom in ("system_information.json", "station_information.json", "vehicle_types.json"):
        fichier = dossier/nom
        if not fichier.is_file():
            logger.warning("%s absent : lancez velo refresh.", nom)
            return
        age = (time.time() - fichier.stat().st_mtime) / 86400
        if age > max_jours:
            logger.warning("%s date de %d jours (maximum %d) : lancez velo refresh.", nom, age, max_jours)
            return
    logger.debug("Données statiques à jour (moins de %d jours).", max_jours)

def get_info(id, d):
    return d[str(id)]

def get_status(id, d):
    return d[str(id)]