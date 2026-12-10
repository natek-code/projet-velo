"""Commande `velo favorites` : gestion des stations favorites (10 au maximum)."""

import json
import logging
from pathlib import Path

from .functions import *

logger = logging.getLogger(__name__)

MAX_FAVORITES = 10


def fichier_favoris():
    """Retourne le chemin de favorites.json dans le dossier de données."""
    return Path(load_config()["data"]["folder"]) / "vlille" / "favorites.json"


def get_favs():
    """Lit la liste des identifiants favoris (liste vide si absente ou illisible)."""
    fav_file = fichier_favoris()
    favorites = {}
    try:
        with open(fav_file, "r", encoding="utf-8") as f:
            favorites = json.load(f)
            return favorites["favorites"]
    except FileNotFoundError:
        logger.debug("Pas encore de fichier de favoris : %s", fav_file)
    except json.JSONDecodeError as e:
        logger.warning("fichier des favoris illisible, liste vide utilisée : %s", e)

    return []


def write_favs(favs):
    """Enregistre la liste des identifiants favoris dans favorites.json."""
    fav_file = fichier_favoris()
    try:
        with open(fav_file, "w", encoding="utf-8") as f:
            json.dump({"favorites": favs}, f)
    except OSError as e:
        logger.error("impossible d'enregistrer les favoris : %s", e)


def calcul_favorites():
    """Associe chaque favori à ses informations et à son état temps réel.

    Returns:
        Liste de tuples (informations, état), un par station favorite.
    """
    favs = get_favs()
    res = []
    if len(favs) == 0:
        return res

    stations_infos = get_stations_info()
    stations_status = get_stations_status()
    for ele in favs:
        info = get_info(ele, stations_infos)
        status = get_status(ele, stations_status)
        res.append((info, status))
    return res


def handle_favorites(args):
    """Affiche les stations favorites avec leurs vélos et places disponibles."""
    data = calcul_favorites()
    if len(data) == 0:
        print(
            "Liste des favoris vide, vous pouvez en ajouter via velo favorites add 'id_station'"
        )
    print(f"{'ID':<{3}} {'Station':<{25}} {'Velos':<{5}} {'Places':<{5}}")
    for info, status in data:
        print(
            f"{info['station_id']:<{3}} {info['name']:<{25}} {status['num_bikes_available']:<{5}} {status['num_docks_available']:<{5}}"
        )


def handle_favorites_add(args):
    """Ajoute args.station_id aux favoris.

    Returns:
        0 si ajoutée, 1 si station inconnue, déjà présente ou liste pleine.
    """
    favs = get_favs()
    stations = get_stations_info()
    if args.station_id not in stations:
        logger.error("l'id de la station n'existe pas : %s", args.station_id)
        return 1
    if args.station_id in favs:
        logger.error("la station %s est déjà dans vos favoris.", args.station_id)
        return 1
    if len(favs) >= MAX_FAVORITES:
        logger.error(
            "liste des favoris pleine, vous pouvez en retirer via velo favorites remove 'id_station'"
        )
        return 1
    favs.append(args.station_id)
    write_favs(favs)
    logger.info(
        "Station %s ajoutée aux favoris (%d/%d).",
        args.station_id,
        len(favs),
        MAX_FAVORITES,
    )
    return 0


def handle_favorites_remove(args):
    """Retire args.station_id des favoris.

    Returns:
        0 si retirée, 1 si la station n'était pas dans les favoris.
    """
    favs = get_favs()
    if args.station_id not in favs:
        logger.error(
            "l'id de cette station n'est pas dans la liste de vos favoris : %s",
            args.station_id,
        )
        return 1
    favs.remove(args.station_id)
    write_favs(favs)
    logger.info("Station %s retirée des favoris.", args.station_id)
    return 0
