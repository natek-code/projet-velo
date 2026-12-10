"""Commande `velo init` : création de la configuration et premier téléchargement."""

import json
import logging
import os
from pathlib import Path

import requests
import yaml

logger = logging.getLogger(__name__)


def handle_init(args):
    """Crée config.yaml, le dossier de données et télécharge les données statiques.

    Ne fait rien si la configuration existe déjà, sauf avec --force.

    Args:
        args: Arguments de la ligne de commande (option force).
    """
    config_file = Path.home() / ".config" / "velo" / "config.yaml"
    data_file = Path.home() / ".local" / "share" / "velo"
    url = "https://media.ilevia.fr/opendata/gbfs.json"

    if not (os.path.isfile(config_file) and os.path.isdir(data_file)) or args.force:
        config_file.parent.mkdir(parents=True, exist_ok=True)
        data_file.mkdir(parents=True, exist_ok=True)

        config_dict = {
            "network": {
                "name": "V'Lille",
                "gbfs_url": "https://media.ilevia.fr/opendata/gbfs.json",
            },
            "data": {"folder": Path.home() / ".local" / "share" / "velo"},
            "refresh": {"max_age_days": 7},  # au - del à : avertissement
            "collect": {"interval_seconds": 120},  # minimum 60
            "alerts": {
                "low_bikes": 2,  # 2 vélos ou moins : presque vide
                "low_docks": 2,  # 2 places ou moins : presque pleine
            },
            "dashboard": {
                "refresh_seconds": 60  # minimum 60
            },
            "logging": {"level": "INFO"},
        }

        with open(config_file, "w") as f:
            yaml.dump(config_dict, f)
        logger.debug("config.yaml écrit : %s", config_file)
        try:
            data = requests.get(url)
            vlille = data_file / "vlille"
            vlille.mkdir(parents=True, exist_ok=True)

            for i in range(4):
                files = data.json()["data"]["en"]["feeds"][i]
                url_files = files["url"]
                name_files = files["name"]
                data_files = requests.get(url_files).json()
                logger.debug("%s téléchargé.", name_files)
                match name_files:
                    case "vehicle_types":
                        with open(vlille / "vehicle_types.json", "w") as f:
                            json.dump(data_files, f)
                    case "station_information":
                        with open(vlille / "station_information.json", "w") as f:
                            json.dump(data_files, f)
                            nb_station = len(data_files["data"]["stations"])
                    case "system_information":
                        with open(vlille / "system_information.json", "w") as f:
                            json.dump(data_files, f)

            print(f"Configuration créée : {Path.home()!s}/.config/velo/config.yaml")
            print(f"Dossier de données créé : {Path.home()!s}/.local/share/velo/")
            print(f"Connexion à V’Lille : OK  {nb_station} station")
        except requests.RequestException as e:
            logger.warning("connexion avec V'Lille impossible : %s", e)
            print(f"Configuration créée : {Path.home()!s}/.config/velo/config.yaml")
            print(f"Dossier de données créé : {Path.home()!s}/.local/share/velo/")

    else:
        logger.warning(
            "configuration déjà existante (utilisez --force pour l'écraser)."
        )
