"""Fonctions partagées : configuration, téléchargement GBFS et lecture des stations."""

import json
import logging
import sys
import time
from pathlib import Path

import requests
import yaml

logger = logging.getLogger(__name__)

CHEMIN_CONFIG = Path.home() / ".config" / "velo" / "config.yaml"


def load_config():
    """Charge ~/.config/velo/config.yaml.

    Returns:
        Le dictionnaire de configuration.

    Raises:
        SystemExit: Si le fichier est absent ou illisible.
    """
    chemin = CHEMIN_CONFIG
    try:
        with open(chemin, encoding="utf-8") as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logger.critical("configuration introuvable : %s. Lancez velo init.", chemin)
        sys.exit(1)
    except yaml.YAMLError as e:
        logger.critical("config.yaml illisible : %s", e)
        sys.exit(1)


def fetch_station_status(gbfs_url=None):
    """Télécharge le flux station_status du réseau.

    Args:
        gbfs_url: URL du fichier gbfs.json (par défaut celle de la configuration).

    Returns:
        Tuple (last_updated, liste des stations).

    Raises:
        ValueError: Si le flux station_status n'est pas déclaré.
    """
    if gbfs_url is None:
        gbfs_url = load_config()["network"]["gbfs_url"]
    logger.debug("Téléchargement de %s", gbfs_url)
    infos = requests.get(gbfs_url, timeout=10).json()
    for feed in infos["data"]["en"]["feeds"]:
        if feed["name"] == "station_status":
            payload = requests.get(feed["url"], timeout=10).json()
            logger.debug(
                "station_status reçu : %d stations, last_updated=%s",
                len(payload["data"]["stations"]),
                payload["last_updated"],
            )
            return payload["last_updated"], payload["data"]["stations"]
    raise ValueError("Flux 'station_status' introuvable")


def get_stations_status():
    """Retourne l'état temps réel des stations, indexé par identifiant."""
    _, stations = fetch_station_status()
    return {str(st["station_id"]): st for st in stations}


def get_stations_info():
    """Lit station_information.json en local.

    Returns:
        Dictionnaire {station_id: informations}, vide si le fichier est absent ou invalide.
    """
    stations_file = (
        Path(load_config()["data"]["folder"]) / "vlille" / "station_information.json"
    )
    stations = {}
    try:
        with open(stations_file, "r", encoding="utf-8") as f:
            stations = json.load(f)["data"]["stations"]
            logger.debug("%d stations lues dans %s", len(stations), stations_file)
            return {str(st["station_id"]): st for st in stations}
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning("liste des stations indisponible (%s) : lancez velo refresh.", e)
    return stations


def verifier_fraicheur():
    """Avertit si les fichiers qui changent rarement sont absents ou trop anciens."""
    config = load_config()
    max_jours = config.get("refresh", {}).get("max_age_days", 7)
    dossier = Path(config["data"]["folder"]) / "vlille"
    for nom in (
        "system_information.json",
        "station_information.json",
        "vehicle_types.json",
    ):
        fichier = dossier / nom
        if not fichier.is_file():
            logger.warning("%s absent : lancez velo refresh.", nom)
            return
        age = (time.time() - fichier.stat().st_mtime) / 86400
        if age > max_jours:
            logger.warning(
                "%s date de %d jours (maximum %d) : lancez velo refresh.",
                nom,
                age,
                max_jours,
            )
            return
    logger.debug("Données statiques à jour (moins de %d jours).", max_jours)


def get_info(id, d):
    """Retourne les informations de la station `id` dans le dictionnaire `d`."""
    return d[str(id)]


def get_status(id, d):
    """Retourne l'état de la station `id` dans le dictionnaire `d`."""
    return d[str(id)]
