"""Commande `velo station` : liste et recherche de stations."""

import logging
import re

from .functions import *

logger = logging.getLogger(__name__)


def handle_station_list(args):
    """Affiche toutes les stations, triées par identifiant."""
    stations = sorted(get_stations_info().values(), key=lambda i: int(i["station_id"]))
    for s in stations:
        print(f"{s['station_id']:<6} {s['name']}")
    return 0


def handle_station_search(args):
    """Affiche les stations dont le nom correspond à l'expression régulière args.texte.

    Returns:
        0 si succès, 1 si l'expression régulière est invalide.
    """
    stations = sorted(get_stations_info().values(), key=lambda i: int(i["station_id"]))
    try:
        pattern = re.compile(args.texte, re.IGNORECASE)
    except re.error:
        logger.error("expression régulière invalide : %s", args.texte)
        return 1

    resultat = [s for s in stations if pattern.search(s["name"])]
    logger.debug("Recherche %r : %d station(s) trouvée(s).", args.texte, len(resultat))

    if not resultat:
        print("Aucune station trouvée.")
        return 0

    for s in resultat:
        print(f"{s['station_id']:<6} {s['name']}")
    return 0
