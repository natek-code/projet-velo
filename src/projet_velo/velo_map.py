"""Commande `velo map` : carte HTML interactive des stations (folium)."""

import argparse
import logging
import webbrowser
from pathlib import Path

import folium
import xyzservices.providers as xyz

from .functions import (
    get_stations_info,
    get_stations_status,
    load_config,
    verifier_fraicheur,
)

logger = logging.getLogger(__name__)


def _couleur_station(
    bikes: int, capacity: int, is_renting: bool, is_installed: bool
) -> str:
    """Retourne une couleur simple selon l'état et le remplissage de la station."""
    if not (is_installed and is_renting):
        return "#6c757d"  # gris : hors service
    if capacity <= 0:
        return "#adb5bd"  # gris clair : capacité inconnue
    ratio = bikes / capacity
    if ratio == 0:
        return "#d62728"  # rouge : vide
    if ratio < 0.25:
        return "#ff7f0e"  # orange : presque vide
    return "#2ca02c"  # vert : vélos disponibles


def handle_map(args: argparse.Namespace) -> int:
    """Génère une carte HTML des stations, affiche son lien et l'ouvre si demandé."""
    logger.debug("Démarrage de la génération de la carte des stations.")
    verifier_fraicheur()

    infos = get_stations_info()
    if not infos:
        logger.error(
            "Impossible de charger station_information.json. Lancez 'velo refresh'."
        )
        return 1

    statuts = get_stations_status()
    if not statuts:
        logger.error("Impossible de récupérer l'état des stations.")
        return 1

    points: list[tuple[str, str, float, float, int, int, int, str]] = []
    for station_id, st_info in infos.items():
        if "lat" not in st_info or "lon" not in st_info:
            logger.debug("Station %s ignorée : coordonnées manquantes.", station_id)
            continue

        lat = float(st_info["lat"])
        lon = float(st_info["lon"])
        nom = str(st_info.get("name", f"Station {station_id}"))
        capacite = int(st_info.get("capacity", 0) or 0)

        st_status = statuts.get(station_id, {})
        bikes = int(st_status.get("num_bikes_available", 0) or 0)
        docks = int(st_status.get("num_docks_available", 0) or 0)
        is_installed = bool(st_status.get("is_installed", 1))
        is_renting = bool(st_status.get("is_renting", 1))

        if capacite <= 0 and (bikes + docks) > 0:
            capacite = bikes + docks

        couleur = _couleur_station(bikes, capacite, is_renting, is_installed)
        points.append((station_id, nom, lat, lon, bikes, docks, capacite, couleur))

    if not points:
        logger.error("Aucune station valide avec coordonnées trouvée.")
        return 1

    centre_lat = sum(p[2] for p in points) / len(points)
    centre_lon = sum(p[3] for p in points) / len(points)
    logger.debug(
        "Centre de la carte calculé : (%f, %f) sur %d stations.",
        centre_lat,
        centre_lon,
        len(points),
    )

    carte = folium.Map(
        location=[centre_lat, centre_lon], zoom_start=13, tiles=xyz.Esri.WorldGrayCanvas
    )

    for station_id, nom, lat, lon, bikes, docks, capacite, couleur in points:
        popup_html = (
            f"<b>{nom}</b> (ID: {station_id})<br>"
            f"Vélos disponibles : <b>{bikes}</b><br>"
            f"Places libres : <b>{docks}</b><br>"
            f"Capacité : <b>{capacite}</b>"
        )
        folium.CircleMarker(
            location=[lat, lon],
            radius=7,
            color=couleur,
            weight=2,
            fill=True,
            fill_color=couleur,
            fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=f"{nom} — {bikes} vélos / {docks} places",
        ).add_to(carte)

    dossier_sortie = (
        Path(
            load_config()
            .get("data", {})
            .get("folder", Path.home() / ".local/share/velo")
        )
        / "vlille"
    )
    dossier_sortie.mkdir(parents=True, exist_ok=True)
    fichier_carte = (dossier_sortie / "carte_stations.html").resolve()

    existant = fichier_carte.exists()
    carte.save(str(fichier_carte))
    if existant:
        logger.info("Carte mise à jour : %s (%d stations)", fichier_carte, len(points))
    else:
        logger.info("Carte créée : %s (%d stations)", fichier_carte, len(points))

    uri = fichier_carte.as_uri()
    print(f"Carte générée : {fichier_carte}")
    print(f"Lien : {uri}")

    if getattr(args, "open_browser", True):
        logger.info("Ouverture de la carte dans le navigateur : %s", uri)
        webbrowser.open(uri)
    else:
        logger.info("Ouverture dans le navigateur désactivée (--no-open).")

    return 0
