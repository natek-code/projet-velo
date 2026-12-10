"""Commande `velo alerts` : stations hors service, vides ou pleines."""

import datetime
import logging

import requests

from .functions import load_config

logger = logging.getLogger(__name__)


def info(url):
    """Télécharge une URL et retourne son contenu JSON.

    Raises:
        requests.HTTPError: Si le serveur répond par une erreur.
    """
    logger.debug("Téléchargement de %s", url)
    reponse = requests.get(url, timeout=10)
    reponse.raise_for_status()
    return reponse.json()


def get_station_status():
    """Télécharge le flux GBFS station_status complet.

    Raises:
        ValueError: Si le flux n'est pas déclaré dans gbfs.json.
    """
    url = load_config()["network"]["gbfs_url"]
    infos = info(url)
    for feed in infos["data"]["en"]["feeds"]:
        if feed["name"] == "station_status":
            return info(feed["url"])
    raise ValueError("Flux 'station_status' introuvable")


def get_station_name():
    """Télécharge le flux GBFS station_information complet.

    Raises:
        ValueError: Si le flux n'est pas déclaré dans gbfs.json.
    """
    url = load_config()["network"]["gbfs_url"]
    infos = info(url)
    for feed in infos["data"]["en"]["feeds"]:
        if feed["name"] == "station_information":
            return info(feed["url"])
    raise ValueError("Flux 'station_information' introuvable")


def calcul_alerts(config, args=None):
    """Classe les stations en alerte.

    Les seuils viennent de --low-bikes / --low-docks, sinon de config.yaml.

    Args:
        config: Configuration chargée depuis config.yaml.
        args: Arguments de la ligne de commande (facultatif).

    Returns:
        Tuple de trois listes de libellés : hors service, vides ou presque,
        pleines ou presque.
    """
    low_bikes_arg = getattr(args, "low_bikes", None) if args is not None else None
    low_docks_arg = getattr(args, "low_docks", None) if args is not None else None

    low_bikes = (
        config["alerts"]["low_bikes"] if low_bikes_arg is None else low_bikes_arg
    )
    low_docks = (
        config["alerts"]["low_docks"] if low_docks_arg is None else low_docks_arg
    )
    logger.debug("Seuils d'alerte : low_bikes=%s, low_docks=%s", low_bikes, low_docks)

    stations = get_station_status()["data"]["stations"]

    hs = []
    en_service = []
    for s in stations:
        if not s["is_installed"] or not s["is_renting"] or not s["is_returning"]:
            hs.append(s["station_id"])
        else:
            en_service.append(s)

    noms = {}
    for s in get_station_name()["data"]["stations"]:
        noms[s["station_id"]] = s["name"]

    hs_name = []
    for station_id in hs:
        hs_name.append(f"{station_id} {noms.get(station_id, 'Inconnue')}")

    low_bike_name = []
    for s in en_service:
        if s["num_bikes_available"] <= low_bikes:
            station_id = s["station_id"]
            low_bike_name.append(
                f"{station_id} {noms.get(station_id, 'Inconnue')} ({s['num_bikes_available']})"
            )

    low_docks_name = []
    for s in en_service:
        if s["num_docks_available"] <= low_docks:
            station_id = s["station_id"]
            places = s["num_docks_available"]
            mot = "places" if places > 1 else "place"
            low_docks_name.append(
                f"{station_id} {noms.get(station_id, 'Inconnue')} ({places} {mot})"
            )

    logger.debug(
        "Alertes : %d hors service, %d vides, %d pleines",
        len(hs_name),
        len(low_bike_name),
        len(low_docks_name),
    )
    return hs_name, low_bike_name, low_docks_name


def handle_alerts(args=None):
    """Affiche les alertes du réseau.

    Args:
        args: Arguments de la ligne de commande (seuils facultatifs).
    """
    config = load_config()
    maintenant = datetime.datetime.now()
    hs_name, low_bike_name, low_docks_name = calcul_alerts(config, args)

    print(
        f"{config['network']['name']} - alertes du {maintenant:%d/%m/%Y} à {maintenant:%H:%M}"
    )
    if not hs_name and not low_bike_name and not low_docks_name:
        print("Aucune alerte.")

    if hs_name:
        print(f"Hors service ({len(hs_name)}) {', '.join(hs_name)}")
    if low_bike_name:
        print(f"Vide ou presque ({len(low_bike_name)}) {', '.join(low_bike_name)}")
    if low_docks_name:
        print(f"Pleine ou presque ({len(low_docks_name)}) {', '.join(low_docks_name)}")


if __name__ == "__main__":
    handle_alerts()
