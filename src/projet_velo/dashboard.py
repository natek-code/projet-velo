import logging
import time

import requests
from rich.panel import Panel
from rich.align import Align
from rich.layout import Layout
from rich.live import Live

from .velo_status import calcul_status
from .functions import load_config
from .velo_favorites import calcul_favorites
from .velo_alerts import calcul_alerts

logger = logging.getLogger(__name__)


def format_header(network_name, resultat, remaining):
    return Align.center(
        f"[bold white]{network_name}[/bold white] — données du "
        f"[cyan]{resultat['maintenant']:%d/%m/%Y}[/cyan] à "
        f"[green]{resultat['maintenant']:%H:%M:%S}[/green]  •  "
        f"Actualisation dans [bold yellow]{remaining}s[/bold yellow]"
    )


def format_colonne(items, message_vide="Aucune"):
    if not items:
        return f"[dim]{message_vide}[/dim]"
    return "\n".join(f" {item}" for item in items)


def build_layout(config, args=None, remaining=0):
    network_name = config["network"]["name"]

    resultat = calcul_status()
    header = format_header(network_name, resultat, remaining)

    info = Align.center(
        f"Stations en service: {resultat['marche']} / {resultat['nombre']}\n"
        f"Hors service: {resultat['nombre'] - resultat['marche']}\n"
        f"Vides: {resultat['vide']}\n"
        f"Pleines: {resultat['plein']}\n"
        f"Taux de remplissage: {round((resultat['velos'] / resultat['places']) * 100)}%"
    )

    data = calcul_favorites()
    fav = []
    if len(data) == 0:
        fav.append("Liste des favoris vide, vous pouvez en ajouter via velo favorites add 'id_station'")
    for station_info, status in data:
        fav.append(
            f"{station_info['station_id']:<3} {station_info['name']:<25} "
            f"{status['num_bikes_available']:<5} {status['num_docks_available']:<5}\n"
        )
    favorites = "".join(fav)

    hs_name, low_bike_name, low_docks_name = calcul_alerts(config, args)
    col_hs = format_colonne(hs_name, "Aucune station HS")
    col_vides = format_colonne(low_bike_name, "Aucune alerte")
    col_pleines = format_colonne(low_docks_name, "Aucune alerte")

    layout = Layout()
    layout.split_column(
        Layout(name="upper", size=3),
        Layout(name="middle", size=10),
        Layout(name="lower", size=20),
    )
    layout["middle"].split_row(Layout(name="left"), Layout(name="right"))
    layout["lower"].split_row(Layout(name="left"), Layout(name="middle"), Layout(name="right"))

    layout["upper"].update(Panel(header))
    layout["middle"]["left"].update(Panel(info, title="Résumé"))
    layout["middle"]["right"].update(Panel(favorites, title="Favoris"))
    layout["lower"]["left"].update(Panel(col_hs, title=f"Hors service ({len(hs_name)})"))
    layout["lower"]["middle"].update(Panel(col_vides, title=f"Vide ou presque ({len(low_bike_name)})"))
    layout["lower"]["right"].update(Panel(col_pleines, title=f"Pleine ou presque ({len(low_docks_name)})"))
    return layout, network_name, resultat


def handle_dashboard(args=None):
    config = load_config()
    config_refresh = config.get("dashboard", {}).get("refresh_seconds", 60)
    arg_refresh = getattr(args, "refresh", None) if args is not None else None

    raw_refresh = config_refresh if arg_refresh is None else arg_refresh
    refresh_seconds = max(60, int(raw_refresh))
    if int(raw_refresh) < 60:
        logger.warning("rafraîchissement de %s s trop court : 60 s utilisées.", raw_refresh)
    logger.info("Tableau de bord lancé, actualisation toutes les %d s (Ctrl+C pour quitter).", refresh_seconds)

    try:
        layout, network_name, resultat = build_layout(config, args, remaining=refresh_seconds)
        with Live(layout, refresh_per_second=1, screen=False) as live:
            while True:
                for remaining in range(refresh_seconds, 0, -1):
                    layout["upper"].update(Panel(format_header(network_name, resultat, remaining)))
                    live.update(layout)
                    time.sleep(1)

                try:
                    layout, network_name, resultat = build_layout(config, args, remaining=refresh_seconds)
                    logger.debug("Tableau de bord actualisé.")
                except (requests.RequestException, KeyError, ValueError) as e:
                    logger.error("actualisation impossible, dernières données conservées : %s", e)
                live.update(layout)
    except KeyboardInterrupt:
        logger.info("Tableau de bord fermé.")


if __name__ == "__main__":
    handle_dashboard()