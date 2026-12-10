"""Commande `velo collect` : enregistrement périodique de l'état des stations en CSV."""

import csv
import logging
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

from .functions import fetch_station_status, load_config

logger = logging.getLogger(__name__)

COLONNES_CSV = [
    "timestamp",
    "station_id",
    "bikes",
    "docks",
    "is_installed",
    "is_renting",
    "is_returning",
    "last_reported",
]


def calculer_fin(args, debut):
    """Calcule l'heure d'arrêt de la collecte.

    Args:
        args: Arguments contenant --duration (ex. 3h, 90m, 120s) ou --until.
        debut: Heure de début de la collecte (avec fuseau).

    Returns:
        Date de fin, ou None si la collecte n'a pas de limite.

    Raises:
        ValueError: Si le format est invalide ou si --until est déjà passé.
    """
    if args.duration:
        verif = re.fullmatch(r"(\d+)([hms])", args.duration.strip().lower())
        if not verif:
            raise ValueError("Format de durée invalide (exemples : 3h, 90m, 120s).")
        valeur, unite = int(verif.group(1)), verif.group(2)
        if unite == "h":
            return debut + timedelta(hours=valeur)
        if unite == "m":
            return debut + timedelta(minutes=valeur)
        return debut + timedelta(seconds=valeur)

    if args.until:
        try:
            date_fin = datetime.strptime(args.until, "%Y-%m-%d %H:%M").astimezone()
        except ValueError:
            raise ValueError('Format de date invalide. Attendu : "AAAA-MM-JJ HH:MM".')
        if date_fin <= debut:
            raise ValueError(
                "La date --until doit être postérieure à l'heure actuelle."
            )
        return date_fin

    return None


def sauvegarder_releve(dossier_historique, maintenant, stations):
    """Ajoute un relevé au fichier CSV du jour (créé avec son en-tête si besoin).

    Args:
        dossier_historique: Dossier contenant les fichiers AAAA-MM-JJ.csv.
        maintenant: Heure du relevé.
        stations: Liste des stations reçues de station_status.
    """
    dossier_historique.mkdir(parents=True, exist_ok=True)
    fichier_csv = dossier_historique / f"{maintenant.strftime('%Y-%m-%d')}.csv"
    existe_deja = fichier_csv.is_file()

    date_iso = maintenant.isoformat(timespec="seconds")

    with open(fichier_csv, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if not existe_deja:
            writer.writerow(COLONNES_CSV)

        for s in stations:
            dernier_signal = s.get("last_reported")
            if dernier_signal:
                signal_iso = (
                    datetime.fromtimestamp(dernier_signal)
                    .astimezone()
                    .isoformat(timespec="seconds")
                )
            else:
                signal_iso = date_iso

            writer.writerow(
                [
                    date_iso,
                    s["station_id"],
                    s.get("num_bikes_available", 0),
                    s.get("num_docks_available", 0),
                    str(bool(s.get("is_installed", False))).lower(),
                    str(bool(s.get("is_renting", False))).lower(),
                    str(bool(s.get("is_returning", False))).lower(),
                    signal_iso,
                ]
            )


def handle_collect(args):
    """Collecte l'état des stations à intervalle régulier.

    S'arrête après --duration, à --until, après un relevé (--once) ou sur Ctrl+C.
    Un relevé identique au précédent (même last_updated) n'est pas enregistré.

    Args:
        args: Arguments de la ligne de commande.

    Returns:
        Code de sortie (0 si succès, 1 si paramètres invalides).
    """
    config = load_config()

    intervalle = (
        args.interval
        if args.interval is not None
        else config.get("collect", {}).get("interval_seconds", 120)
    )
    if intervalle < 60:
        logger.error("l'intervalle minimum est de 60 secondes (reçu : %s).", intervalle)
        return 1

    debut = datetime.now().astimezone()
    try:
        fin = calculer_fin(args, debut)
    except ValueError as e:
        logger.error("%s", e)
        return 1

    url_gbfs = config["network"]["gbfs_url"]
    dossier_historique = Path(config["data"]["folder"]) / "vlille" / "history"

    derniere_maj = None
    nb_releves = 0
    premier_releve = None
    dernier_releve = None

    logger.info(
        "Démarrage de la collecte, intervalle %s s (Ctrl+C pour arrêter)...", intervalle
    )

    try:
        while True:
            maintenant = datetime.now().astimezone()
            if fin and maintenant >= fin:
                break

            try:
                maj_api, stations = fetch_station_status(url_gbfs)
                logger.debug("last_updated reçu : %s", maj_api)

                if maj_api == derniere_maj:
                    logger.info("Relevé ignoré (données inchangées).")
                else:
                    sauvegarder_releve(dossier_historique, maintenant, stations)
                    derniere_maj = maj_api
                    nb_releves += 1
                    if premier_releve is None:
                        premier_releve = maintenant
                    dernier_releve = maintenant
                    logger.info(
                        "Relevé #%d enregistré (%d stations).",
                        nb_releves,
                        len(stations),
                    )

            except (
                requests.RequestException,
                KeyError,
                ValueError,
                RuntimeError,
                OSError,
            ) as e:
                logger.exception(
                    "collecte impossible : %s (nouvel essai au prochain cycle)", e
                )

            if args.once:
                break

            pause = float(intervalle)
            if fin:
                temps_restant = (fin - datetime.now().astimezone()).total_seconds()
                if temps_restant <= 0:
                    break
                pause = min(pause, temps_restant)

            logger.debug("Prochain relevé dans %.0f s.", pause)
            time.sleep(pause)

    except KeyboardInterrupt:
        logger.info("Arrêt demandé par l'utilisateur.")

    debut_str = (
        premier_releve.strftime("%d/%m/%Y %H:%M:%S") if premier_releve else "aucun"
    )
    fin_str = (
        dernier_releve.strftime("%d/%m/%Y %H:%M:%S") if dernier_releve else "aucun"
    )
    print(f"Bilan : {nb_releves} relevé(s) | Début : {debut_str} | Fin : {fin_str}")
    logger.debug(
        "Bilan : %d relevé(s), début %s, fin %s", nb_releves, debut_str, fin_str
    )
    return 0
