"""Tests unitaires du projet (pytest)."""

import csv
from argparse import Namespace
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from projet_velo import (
    functions,
    velo_alerts,
    velo_collect,
    velo_favorites,
    velo_history,
    velo_query,
    velo_station,
    velo_status,
)


@pytest.fixture
def config_test(tmp_path):
    """Configuration minimale pointant vers un dossier temporaire."""
    return {
        "network": {
            "name": "V'Lille",
            "gbfs_url": "https://exemple.test/gbfs.json",
        },
        "data": {"folder": str(tmp_path)},
        "collect": {"interval_seconds": 120},
        "alerts": {"low_bikes": 2, "low_docks": 2},
    }


@pytest.fixture
def infos_stations():
    """Informations statiques de quelques stations fictives."""
    return {
        "42": {"station_id": "42", "name": "Vauban"},
        "43": {"station_id": "43", "name": "Gare Lille Flandres"},
        "44": {"station_id": "44", "name": "Gare Lille Europe"},
        "27": {"station_id": "27", "name": "Cormontaigne"},
    }


@pytest.fixture
def statuts_stations():
    """États temps réel des stations fictives."""
    return [
        {
            "station_id": "42",
            "num_bikes_available": 5,
            "num_docks_available": 15,
            "is_installed": 1,
            "is_renting": 1,
            "is_returning": 1,
            "last_reported": 1700000000,
        },
        {
            "station_id": "43",
            "num_bikes_available": 0,
            "num_docks_available": 20,
            "is_installed": 1,
            "is_renting": 1,
            "is_returning": 1,
            "last_reported": 1700000000,
        },
        {
            "station_id": "44",
            "num_bikes_available": 19,
            "num_docks_available": 1,
            "is_installed": 1,
            "is_renting": 1,
            "is_returning": 1,
            "last_reported": 1700000000,
        },
        {
            "station_id": "27",
            "num_bikes_available": 0,
            "num_docks_available": 0,
            "is_installed": 0,
            "is_renting": 0,
            "is_returning": 0,
            "last_reported": 1700000000,
        },
    ]


def fausse_reponse(contenu):
    """Crée une fausse réponse requests dont json() renvoie `contenu`."""
    rep = MagicMock()
    rep.json.return_value = contenu
    return rep


def test_recuperation_statuts_succes():
    """fetch_station_status suit gbfs.json et renvoie les stations."""
    donnees_gbfs = {
        "data": {
            "en": {
                "feeds": [
                    {"name": "station_status", "url": "https://exemple.test/status"}
                ]
            }
        }
    }
    donnees_statuts = {
        "last_updated": 1700000100,
        "data": {"stations": [{"station_id": "42", "num_bikes_available": 3}]},
    }

    with patch(
        "projet_velo.functions.requests.get",
        side_effect=[fausse_reponse(donnees_gbfs), fausse_reponse(donnees_statuts)],
    ):
        derniere_maj, stations = functions.fetch_station_status(
            "https://exemple.test/gbfs.json"
        )

    assert derniere_maj == 1700000100
    assert len(stations) == 1
    assert stations[0]["station_id"] == "42"


def test_recuperation_statuts_flux_introuvable():
    """fetch_station_status lève ValueError sans flux station_status."""
    donnees_gbfs = {"data": {"en": {"feeds": [{"name": "other", "url": "x"}]}}}
    with (
        patch(
            "projet_velo.functions.requests.get",
            return_value=fausse_reponse(donnees_gbfs),
        ),
        pytest.raises(ValueError, match="station_status"),
    ):
        functions.fetch_station_status("https://exemple.test/gbfs.json")


def test_calcul_statut(statuts_stations):
    """calcul_status compte correctement stations, vélos et places."""
    dico_statuts = {}
    for s in statuts_stations:
        dico_statuts[s["station_id"]] = s

    with patch(
        "projet_velo.velo_status.get_stations_status", return_value=dico_statuts
    ):
        resultat = velo_status.calcul_status()

    assert resultat["nombre"] == 4
    assert resultat["marche"] == 3
    assert resultat["vide"] == 2
    assert resultat["plein"] == 1
    assert resultat["velos"] == 24
    assert resultat["places"] == 36


def test_station_recherche(infos_stations, capsys, caplog):
    """La recherche de station filtre par expression régulière."""
    with patch(
        "projet_velo.velo_station.get_stations_info",
        return_value=infos_stations,
    ):
        code_ok = velo_station.handle_station_search(Namespace(texte="gare"))
        sortie_ok = capsys.readouterr().out
        assert code_ok == 0
        assert "Gare Lille Flandres" in sortie_ok
        assert "Vauban" not in sortie_ok

        code_aucun = velo_station.handle_station_search(Namespace(texte="inexistant"))
        assert code_aucun == 0
        assert "Aucune station trouvée." in capsys.readouterr().out

        caplog.clear()
        code_erreur = velo_station.handle_station_search(Namespace(texte="[invalide"))
        assert code_erreur == 1
        assert "expression régulière invalide" in caplog.text


def test_favoris_ajout_et_suppression(tmp_path, monkeypatch, infos_stations, caplog):
    """Ajout puis retrait d'un favori, avec les cas d'erreur."""
    fichier_favoris = tmp_path / "favorites.json"
    monkeypatch.setattr(velo_favorites, "fichier_favoris", lambda: fichier_favoris)

    with patch(
        "projet_velo.velo_favorites.get_stations_info",
        return_value=infos_stations,
    ):
        velo_favorites.handle_favorites_add(Namespace(station_id="42"))
        assert velo_favorites.get_favs() == ["42"]

        velo_favorites.handle_favorites_add(Namespace(station_id="42"))
        assert velo_favorites.get_favs() == ["42"]

        velo_favorites.handle_favorites_remove(Namespace(station_id="42"))
        assert velo_favorites.get_favs() == []

        liste_pleine = [str(i) for i in range(velo_favorites.MAX_FAVORITES)]
        velo_favorites.write_favs(liste_pleine)
        caplog.clear()
        velo_favorites.handle_favorites_add(Namespace(station_id="42"))
        assert "liste des favoris pleine" in caplog.text


def test_calcul_alertes(config_test, infos_stations, statuts_stations):
    """calcul_alerts classe les stations hors service, vides et pleines."""
    donnees_statuts = {"data": {"stations": statuts_stations}}
    donnees_infos = {"data": {"stations": list(infos_stations.values())}}

    with (
        patch(
            "projet_velo.velo_alerts.get_station_status", return_value=donnees_statuts
        ),
        patch("projet_velo.velo_alerts.get_station_name", return_value=donnees_infos),
    ):
        hors_service, vides, pleines = velo_alerts.calcul_alerts(config_test)
        assert hors_service == ["27 Cormontaigne"]
        assert vides == ["43 Gare Lille Flandres (0)"]
        assert pleines == ["44 Gare Lille Europe (1 place)"]

        _, vides_option, _ = velo_alerts.calcul_alerts(
            config_test, Namespace(low_bikes=5, low_docks=None)
        )
        assert len(vides_option) == 2
        assert "42 Vauban (5)" in vides_option


@pytest.mark.parametrize(
    "duree_texte, ecart_attendu",
    [
        ("3h", timedelta(hours=3)),
        ("90m", timedelta(minutes=90)),
    ],
)
def test_calculer_fin_valide(duree_texte, ecart_attendu):
    """calculer_fin accepte les durées valides."""
    debut = datetime(2026, 11, 18, 8, 0, 0).astimezone()
    args = Namespace(duration=duree_texte, until=None)
    assert velo_collect.calculer_fin(args, debut) == debut + ecart_attendu


@pytest.mark.parametrize(
    "args",
    [
        Namespace(duration="abc", until=None),
        Namespace(duration=None, until="2020-01-01 00:00"),
    ],
)
def test_calculer_fin_invalide(args):
    """calculer_fin refuse les durées et dates invalides."""
    debut = datetime(2026, 11, 18, 8, 0, 0).astimezone()
    with pytest.raises(ValueError):
        velo_collect.calculer_fin(args, debut)


def test_sauvegarder_releve_csv(tmp_path):
    """sauvegarder_releve écrit l'en-tête puis une ligne par station."""
    dossier = tmp_path / "history"
    date_releve = datetime(2026, 11, 18, 8, 0, 0).astimezone()
    stations_test = [
        {
            "station_id": "42",
            "num_bikes_available": 3,
            "num_docks_available": 17,
            "is_installed": 1,
            "is_renting": 1,
            "is_returning": 0,
            "last_reported": 1700000000,
        }
    ]

    velo_collect.sauvegarder_releve(dossier, date_releve, stations_test)

    fichier = dossier / "2026-11-18.csv"
    assert fichier.is_file()
    with open(fichier, encoding="utf-8", newline="") as f:
        lignes = list(csv.reader(f))

    assert len(lignes) == 2
    assert lignes[0] == velo_collect.COLONNES_CSV
    assert lignes[1][1:7] == ["42", "3", "17", "true", "true", "false"]


def test_calculer_periodes():
    """calculer_periodes coupe les périodes au-delà de l'écart."""
    base = datetime(2026, 11, 18, 8, 0, 0).astimezone()
    releves = [
        base,
        base + timedelta(minutes=2),
        base + timedelta(minutes=4),
        base + timedelta(minutes=30),
        base + timedelta(minutes=32),
    ]
    periodes = velo_history.calculer_periodes(releves, timedelta(minutes=6))

    assert len(periodes) == 2
    assert periodes[0].nombre == 3
    assert periodes[1].nombre == 2


@pytest.mark.parametrize("texte, debut_attendu, fin_attendue", [("7-9", 7, 9)])
def test_lire_heures_valides(texte, debut_attendu, fin_attendue):
    """lire_heures accepte les plages horaires valides."""
    debut, fin = velo_query.lire_heures(texte)
    assert debut == debut_attendu
    assert fin == fin_attendue


@pytest.mark.parametrize("texte", ["9-7", "matin"])
def test_lire_heures_invalides(texte):
    """lire_heures refuse les plages horaires invalides."""
    with pytest.raises(ValueError):
        velo_query.lire_heures(texte)


def test_valeur_metrique():
    """valeur_metrique calcule moyennes et taux."""
    groupe = {"n": 4, "velos": 10, "places": 30, "vides": 1, "pleins": 2}
    assert velo_query.valeur_metrique(groupe, "avg_bikes") == 2.5
    assert velo_query.valeur_metrique(groupe, "avg_docks") == 7.5
    assert velo_query.valeur_metrique(groupe, "empty_rate") == 25.0
    assert velo_query.valeur_metrique(groupe, "full_rate") == 50.0
