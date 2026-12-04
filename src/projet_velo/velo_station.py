import json
import logging
from pathlib import Path
import re
from .functions import *

logger = logging.getLogger(__name__)

def handle_station_list(args):
    stations = sorted(get_stations_info().values(), key = lambda i : int(i["station_id"]))
    for s in stations:
        print(f"{s['station_id']:<6} {s['name']}")
    return 0


def handle_station_search(args):
    stations = sorted(get_stations_info().values(), key = lambda i : int(i["station_id"]))    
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