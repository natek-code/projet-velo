"""Commande `velo query` : métriques calculées sur l'historique collecté."""

import csv
import logging
import re
from bisect import bisect_right
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path

from .functions import get_stations_info, load_config
from .velo_history import (
    FACTEUR_ECART,
    INTERVALLE_PAR_DEFAUT,
    calculer_periodes,
    lire_date,
)

logger = logging.getLogger(__name__)

JOURS = {
    "lun": 0,
    "mon": 0,
    "mar": 1,
    "tue": 1,
    "mer": 2,
    "wed": 2,
    "jeu": 3,
    "thu": 3,
    "ven": 4,
    "fri": 4,
    "sam": 5,
    "sat": 5,
    "dim": 6,
    "sun": 6,
}
NOMS_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
ENTETES_GROUPE = {
    None: "Sélection",
    "station": "Station",
    "hour": "Heure",
    "weekday": "Jour",
    "day": "Jour",
}
METRIQUES_TAUX = ("empty_rate", "full_rate")


def lire_borne(texte: str, fin_de_jour: bool = False) -> datetime:
    """Lit 'AAAA-MM-JJ' ou 'AAAA-MM-JJ HH:MM'. Une date seule en fin de plage inclut tout le jour."""
    try:
        valeur = datetime.strptime(texte, "%Y-%m-%d %H:%M")
    except ValueError:
        try:
            valeur = datetime.strptime(texte, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"format de date invalide : {texte} (attendu : AAAA-MM-JJ ou AAAA-MM-JJ HH:MM)."
            )
        if fin_de_jour:
            valeur += timedelta(days=1)
    return valeur.astimezone()


def lire_jours(texte: str) -> set[int]:
    """Lit 'weekdays', 'weekend' ou une liste de jours (lun,mar,... ou mon,tue,...)."""
    t = texte.strip().lower()
    if t == "weekdays":
        return set(range(5))
    if t == "weekend":
        return {5, 6}
    jours = set()
    for morceau in t.split(","):
        cle = morceau.strip()[:3]
        if cle not in JOURS:
            raise ValueError(f"jour inconnu : {morceau.strip()}.")
        jours.add(JOURS[cle])
    return jours


def lire_heures(texte: str) -> tuple[int, int]:
    """Lit une plage 'D-F' : les relevés de l'heure D incluse à l'heure F exclue."""
    correspondance = re.fullmatch(r"\s*(\d{1,2})\s*-\s*(\d{1,2})\s*", texte)
    if not correspondance:
        raise ValueError("plage horaire invalide (exemple : 7-9).")
    debut, fin = int(correspondance.group(1)), int(correspondance.group(2))
    if not 0 <= debut < fin <= 24:
        raise ValueError(
            "plage horaire invalide : l'heure de début doit être inférieure à celle de fin."
        )
    return debut, fin


def lire_selection(args):
    """Lit les options de sélection de la commande query.

    Args:
        args: Arguments contenant date, date_from, date_to, days et hours.

    Returns:
        Tuple (début, fin, jours, heures) ; chaque élément vaut None s'il n'est pas filtré.

    Raises:
        ValueError: Si une option est invalide ou incohérente.
    """
    if args.date and (args.date_from or args.date_to):
        raise ValueError("--date ne peut pas être combiné avec --from ou --to.")
    if args.date:
        debut = lire_borne(args.date)
        fin = lire_borne(args.date, fin_de_jour=True)
    else:
        debut = lire_borne(args.date_from) if args.date_from else None
        fin = lire_borne(args.date_to, fin_de_jour=True) if args.date_to else None
    if debut and fin and debut >= fin:
        raise ValueError("la fin de la plage doit être postérieure au début.")
    jours = lire_jours(args.days) if args.days else None
    heures = lire_heures(args.hours) if args.hours else None
    return debut, fin, jours, heures


def lire_lignes(dossier_historique: Path) -> list[tuple]:
    """Retourne (relevé, station_id, vélos, places, en_service) pour chaque ligne du historique."""
    lignes = []
    for fichier_csv in sorted(dossier_historique.glob("*.csv")):
        try:
            lire_date(fichier_csv.stem)
        except ValueError:
            continue
        with open(fichier_csv, encoding="utf-8", newline="") as f:
            lecteur = csv.reader(f)
            next(lecteur, None)
            nb_invalides = 0
            for ligne in lecteur:
                if not ligne:
                    continue
                if len(ligne) < 8:
                    nb_invalides += 1
                    continue
                try:
                    releve = datetime.fromisoformat(ligne[0])
                    velos, places = int(ligne[2]), int(ligne[3])
                except ValueError:
                    nb_invalides += 1
                    continue
                en_service = (
                    ligne[4] == "true" and ligne[5] == "true" and ligne[6] == "true"
                )
                lignes.append((releve, ligne[1], velos, places, en_service))
            if nb_invalides:
                logger.warning(
                    "%s : %d ligne(s) invalide(s) ignorée(s).",
                    fichier_csv.name,
                    nb_invalides,
                )
    return lignes


def libelle_groupe(cle, by: str | None, noms_stations: dict) -> str:
    """Retourne le libellé affiché pour une clé de regroupement.

    Args:
        cle: Clé produite par cle_groupe.
        by: Type de regroupement (None, station, hour, weekday ou day).
        noms_stations: Informations des stations, utilisées si by vaut 'station'.
    """
    if by is None:
        return "Ensemble"
    if by == "station":
        return f"{cle} {noms_stations.get(cle, {}).get('name', 'Inconnue')}"
    if by == "hour":
        return f"{cle:02d} h"
    if by == "weekday":
        return NOMS_JOURS[cle].capitalize()
    return f"{cle:%d/%m/%Y}"


def cle_groupe(releve: datetime, station_id: str, by: str | None):
    """Retourne la clé de regroupement d'un relevé selon `by`."""
    if by is None:
        return None
    if by == "station":
        return station_id
    if by == "hour":
        return releve.hour
    if by == "weekday":
        return releve.weekday()
    return releve.date()


def valeur_metrique(groupe: dict, metrique: str) -> float:
    """Calcule une métrique sur un groupe de relevés.

    Args:
        groupe: Totaux du groupe (n, velos, places, vides, pleins).
        metrique: avg_bikes, avg_docks, empty_rate ou full_rate.

    Returns:
        Moyenne, ou pourcentage pour les taux.
    """
    n = groupe["n"]
    if metrique == "avg_bikes":
        return groupe["velos"] / n
    if metrique == "avg_docks":
        return groupe["places"] / n
    if metrique == "empty_rate":
        return groupe["vides"] / n * 100
    return groupe["pleins"] / n * 100


def formater_valeur(metrique: str, valeur: float) -> str:
    """Formate une valeur : pourcentage entier pour les taux, une décimale sinon."""
    if metrique in METRIQUES_TAUX:
        return f"{valeur:.0f} %"
    return f"{valeur:.1f}"


def handle_query_metric(args) -> int:
    """Filtre l'historique, regroupe les relevés et affiche les métriques.

    Les résultats sont triés par la première métrique demandée, en ordre décroissant.

    Returns:
        Code de sortie (0 si succès, 1 si sélection invalide ou vide).
    """
    config = load_config()
    dossier_historique = Path(config["data"]["folder"]) / "vlille" / "history"
    intervalle = config.get("collect", {}).get(
        "interval_seconds", INTERVALLE_PAR_DEFAUT
    )
    seuil_vide = config.get("alerts", {}).get("low_bikes", 2)
    seuil_plein = config.get("alerts", {}).get("low_docks", 2)
    ecart = timedelta(seconds=intervalle * FACTEUR_ECART)

    try:
        debut, fin, jours, heures = lire_selection(args)
    except ValueError as e:
        logger.error("%s", e)
        return 1

    if not dossier_historique.is_dir() or not any(dossier_historique.glob("*.csv")):
        logger.error(
            "aucun historique enregistré. Lancez `velo collect` pour en créer un."
        )
        return 1
    lignes = lire_lignes(dossier_historique)
    if not lignes:
        logger.error(
            "aucun historique enregistré. Lancez `velo collect` pour en créer un."
        )
        return 1

    periodes = calculer_periodes(sorted({ligne[0] for ligne in lignes}), ecart)
    logger.debug("%d ligne(s) lues, %d période(s)", len(lignes), len(periodes))
    debuts_periodes = [p.debut for p in periodes]

    def numero_periode(releve: datetime) -> int:
        return periodes[bisect_right(debuts_periodes, releve) - 1].numero

    selection = []
    for releve, station_id, velos, places, en_service in lignes:
        if debut and releve < debut:
            continue
        if fin and releve >= fin:
            continue
        if jours is not None and releve.weekday() not in jours:
            continue
        if heures and not (heures[0] <= releve.hour < heures[1]):
            continue
        if args.station and station_id != args.station:
            continue
        if args.period and numero_periode(releve) not in args.period:
            continue
        if not en_service:
            continue  # stations hors service exclues, comme dans velo alerts
        selection.append((releve, station_id, velos, places))

    logger.debug("%d ligne(s) retenue(s) par la sélection.", len(selection))
    if not selection:
        logger.error("aucune donnée pour cette sélection.")
        print("Périodes disponibles :")
        for p in periodes:
            print(
                f"  {p.numero} : {p.debut:%d/%m/%Y %H:%M} au {p.fin:%d/%m/%Y %H:%M} ({p.nombre} relevés)"
            )
        return 1

    releves = sorted({ligne[0] for ligne in selection})
    numeros = sorted({numero_periode(r) for r in releves})
    interruptions = any(b - a >= ecart for a, b in pairwise(releves))
    print(
        f"Données : périodes {', '.join(str(n) for n in numeros)} - {len(releves)} relevés"
    )
    if interruptions:
        logger.warning("la sélection comporte des interruptions.")

    noms_stations = get_stations_info() if args.by == "station" else {}
    groupes: dict = {}
    for releve, station_id, velos, places in selection:
        cle = cle_groupe(releve, station_id, args.by)
        g = groupes.setdefault(
            cle,
            {
                "n": 0,
                "velos": 0,
                "places": 0,
                "vides": 0,
                "pleins": 0,
                "releves": set(),
            },
        )
        g["n"] += 1
        g["velos"] += velos
        g["places"] += places
        if velos <= seuil_vide:
            g["vides"] += 1
        if places <= seuil_plein:
            g["pleins"] += 1
        g["releves"].add(releve)

    resultats = sorted(
        groupes.items(),
        key=lambda item: valeur_metrique(item[1], args.metrics[0]),
        reverse=True,
    )
    if args.top:
        resultats = resultats[: args.top]

    print()
    entete = (
        f"{ENTETES_GROUPE[args.by]:<22}"
        + "".join(f"{m:>13}" for m in args.metrics)
        + f"{'Relevés':>9}"
    )
    print(entete)
    for cle, g in resultats:
        ligne = f"{libelle_groupe(cle, args.by, noms_stations):<22}"
        ligne += "".join(
            f"{formater_valeur(m, valeur_metrique(g, m)):>13}" for m in args.metrics
        )
        ligne += f"{len(g['releves']):>9}"
        print(ligne)
    return 0
