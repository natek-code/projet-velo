"""Commande `velo history` : périodes de collecte présentes dans l'historique."""

import csv
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .functions import load_config

logger = logging.getLogger(__name__)

INTERVALLE_PAR_DEFAUT = 120
FACTEUR_ECART = 3


@dataclass
class Periode:
    """Période de collecte continue.

    Attributes:
        numero: Numéro de la période (à partir de 1).
        debut: Premier relevé de la période.
        fin: Dernier relevé de la période.
        nombre: Nombre de relevés.
    """

    numero: int
    debut: datetime
    fin: datetime
    nombre: int


def lire_date(texte: str) -> date:
    """Convertit une date 'AAAA-MM-JJ' en objet date.

    Raises:
        ValueError: Si le format est invalide.
    """
    return datetime.strptime(texte, "%Y-%m-%d").date()


def lire_releves(
    dossier_historique: Path, date_debut: date | None, date_fin: date | None
) -> list[datetime]:
    """Lit les horodatages distincts des fichiers CSV de l'historique.

    Args:
        dossier_historique: Dossier contenant les fichiers AAAA-MM-JJ.csv.
        date_debut: Premier jour à lire (None pour aucune limite).
        date_fin: Dernier jour à lire (None pour aucune limite).

    Returns:
        Liste triée des horodatages de relevé.
    """
    releves: set[datetime] = set()
    for fichier_csv in sorted(dossier_historique.glob("*.csv")):
        try:
            jour_fichier = lire_date(fichier_csv.stem)
        except ValueError:
            continue
        if date_debut and jour_fichier < date_debut:
            continue
        if date_fin and jour_fichier > date_fin:
            continue

        with open(fichier_csv, encoding="utf-8", newline="") as f:
            lecteur = csv.reader(f)
            next(lecteur, None)
            nb_invalides = 0
            for ligne in lecteur:
                if not ligne:
                    continue
                try:
                    releves.add(datetime.fromisoformat(ligne[0]))
                except ValueError:
                    nb_invalides += 1
            if nb_invalides:
                logger.warning(
                    "%s : %d ligne(s) invalide(s) ignorée(s).",
                    fichier_csv.name,
                    nb_invalides,
                )
    return sorted(releves)


def calculer_periodes(releves: list[datetime], ecart: timedelta) -> list[Periode]:
    """Regroupe des relevés triés en périodes continues.

    Args:
        releves: Horodatages triés.
        ecart: Écart à partir duquel une nouvelle période commence.

    Returns:
        Liste des périodes, numérotées dans l'ordre.
    """
    periodes: list[Periode] = []
    for releve in releves:
        if periodes and releve - periodes[-1].fin < ecart:
            derniere = periodes[-1]
            derniere.fin = releve
            derniere.nombre += 1
        else:
            periodes.append(Periode(len(periodes) + 1, releve, releve, 1))
    return periodes


def formater_duree(duree: timedelta) -> str:
    """Formate une durée en 'X min' ou 'H h MM'."""
    minutes_totales = int(duree.total_seconds()) // 60
    heures, minutes = divmod(minutes_totales, 60)
    if heures == 0:
        return f"{minutes} min"
    return f"{heures} h {minutes:02d}"


def handle_history(args) -> int:
    """Affiche les périodes collectées, filtrées par --from / --to.

    Returns:
        Code de sortie (0 si succès, 1 si dates invalides).
    """
    config = load_config()
    nom_reseau = config.get("network", {}).get("name", "V'Lille")
    intervalle = config.get("collect", {}).get(
        "interval_seconds", INTERVALLE_PAR_DEFAUT
    )
    dossier_historique = Path(config["data"]["folder"]) / "vlille" / "history"

    try:
        date_debut = lire_date(args.date_from) if args.date_from else None
        date_fin = lire_date(args.date_to) if args.date_to else None
    except ValueError:
        logger.error("format de date invalide. Attendu : AAAA-MM-JJ.")
        return 1
    if date_debut and date_fin and date_debut > date_fin:
        logger.error("--from doit être antérieur ou égal à --to.")
        return 1

    if not dossier_historique.is_dir() or not any(dossier_historique.glob("*.csv")):
        print(f"Aucun historique enregistré pour {nom_reseau}.")
        print(
            "Lancez `velo collect` pour commencer à enregistrer l'évolution du réseau."
        )
        return 0

    releves = lire_releves(dossier_historique, None, None)
    if not releves:
        print(f"Aucun historique enregistré pour {nom_reseau}.")
        print(
            "Lancez `velo collect` pour commencer à enregistrer l'évolution du réseau."
        )
        return 0

    periodes = calculer_periodes(releves, timedelta(seconds=intervalle * FACTEUR_ECART))
    logger.debug(
        "%d relevé(s) lus, %d période(s), seuil de coupure %d s",
        len(releves),
        len(periodes),
        intervalle * FACTEUR_ECART,
    )

    if date_debut or date_fin:
        debut_plage = (
            datetime.combine(date_debut, datetime.min.time()).astimezone()
            if date_debut
            else None
        )
        fin_plage = (
            datetime.combine(
                date_fin + timedelta(days=1), datetime.min.time()
            ).astimezone()
            if date_fin
            else None
        )
        periodes = [
            p
            for p in periodes
            if (debut_plage is None or p.fin >= debut_plage)
            and (fin_plage is None or p.debut < fin_plage)
        ]

    total_releves = sum(p.nombre for p in periodes)
    print(
        f"Historique {nom_reseau} : {len(periodes)} période(s), {total_releves} relevé(s)"
    )
    if not periodes:
        print("Aucune période enregistrée sur cette plage de dates.")
        return 0

    print()
    print(f"{'#':>3}  {'Début':<16}  {'Fin':<16}  {'Durée':>8}  {'Relevés':>7}")
    for p in periodes:
        print(
            f"{p.numero:>3}  {p.debut:%d/%m/%Y %H:%M}  {p.fin:%d/%m/%Y %H:%M}  "
            f"{formater_duree(p.fin - p.debut):>8}  {p.nombre:>7}"
        )
    return 0
