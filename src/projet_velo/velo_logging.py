"""Configuration du logging : messages vers la console et vers le fichier velo.log."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .functions import CHEMIN_CONFIG, load_config

DOSSIER_PAR_DEFAUT = Path.home() / ".local" / "share" / "velo"
NOM_FICHIER_LOG = "velo.log"
NIVEAU_PAR_DEFAUT = "INFO"
NIVEAUX = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
PREFIXES = {
    logging.DEBUG: "Debug : ",
    logging.WARNING: "Avertissement : ",
    logging.ERROR: "Erreur : ",
    logging.CRITICAL: "Erreur critique : ",
}


class FormatConsole(logging.Formatter):
    """Affichage court dans la console : jamais de trace d'exception."""

    def format(self, record: logging.LogRecord) -> str:
        """Formate un message en '[HH:MM:SS] Préfixe : message'."""
        heure = self.formatTime(record, "%H:%M:%S")
        return f"[{heure}] {PREFIXES.get(record.levelno, '')}{record.getMessage()}"


def configurer_logs(niveau_option: str | None = None) -> None:
    """Prépare le logger du paquet.

    Priorité du niveau : option --log-level, puis config.yaml, puis INFO.
    Lève ValueError si le niveau demandé n'existe pas.
    """
    # sans config.yaml (avant velo init), on garde les valeurs par défaut
    config = (load_config() if CHEMIN_CONFIG.is_file() else None) or {}
    niveau = niveau_option or (config.get("logging") or {}).get(
        "level", NIVEAU_PAR_DEFAUT
    )
    niveau = str(niveau).upper()
    if niveau not in NIVEAUX:
        raise ValueError(
            f"réglage logging.level invalide : {niveau} (valeurs possibles : {', '.join(NIVEAUX)})."
        )

    logger = logging.getLogger(__package__)
    logger.setLevel(niveau)
    logger.propagate = False
    for ancien in list(logger.handlers):
        logger.removeHandler(ancien)
        ancien.close()

    console = logging.StreamHandler()
    console.setFormatter(FormatConsole())
    logger.addHandler(console)

    dossier = Path((config.get("data") or {}).get("folder") or DOSSIER_PAR_DEFAUT)
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        fichier = RotatingFileHandler(
            dossier / NOM_FICHIER_LOG,
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
    except OSError as e:
        logger.warning("impossible d'écrire le fichier de log : %s", e)
        return
    fichier.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-8s %(name)s : %(message)s")
    )
    logger.addHandler(fichier)
    logger.debug(
        "Logs configurés : niveau %s, fichier %s", niveau, dossier / NOM_FICHIER_LOG
    )
