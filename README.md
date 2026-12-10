# projet-velo — l'outil `velo`

`velo` est un outil en ligne de commande qui consulte et analyse un réseau de vélos en libre-service publié au format **GBFS** (par défaut **V'Lille**, réseau Ilévia de Lille).

Il permet de voir l'état du réseau en temps réel, de chercher des stations, de suivre ses stations favorites, de repérer les stations vides, pleines ou hors service, et d'enregistrer un historique pour l'analyser ensuite.

---

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Initialisation du projet](#initialisation-du-projet)
3. [Commandes](#commandes)
4. [Configuration](#configuration)
5. [Tests](#tests)
6. [Résultats attendus](#résultats-attendus)
7. [Structure du projet](#structure-du-projet)
8. [Dépannage](#dépannage)

---

## Fonctionnalités

| Fonctionnalité | Commande | Ce qu'elle fait |
|---|---|---|
| Initialisation | `velo init` | Crée le fichier de configuration, le dossier de données et télécharge la liste des stations |
| Mise à jour des données | `velo refresh` | Retélécharge les données qui changent rarement (stations, types de vélos, infos du système) |
| État du réseau | `velo status` | Résumé en temps réel : stations en service, vides, pleines, vélos disponibles, taux de remplissage |
| Recherche de stations | `velo station list` / `velo station search` | Liste toutes les stations ou cherche par nom (expression régulière, sans tenir compte des majuscules) |
| Favoris | `velo favorites` | Ajoute, retire et affiche jusqu'à **10** stations favorites avec leurs vélos et places libres |
| Alertes | `velo alerts` | Liste les stations hors service, vides ou presque, pleines ou presque (seuils réglables) |
| Tableau de bord | `velo dashboard` | Écran en direct (bibliothèque `rich`) qui se met à jour toutes les 60 s minimum |
| Collecte | `velo collect` | Enregistre l'état de toutes les stations à intervalle régulier dans des fichiers CSV (un par jour) |
| Historique | `velo history` | Affiche les périodes de collecte enregistrées |
| Analyse | `velo query` | Calcule des statistiques sur l'historique (moyennes, taux de stations vides ou pleines) avec filtres et regroupements |
| Journalisation | `--log-level` | Messages courts dans la console, détails complets dans le fichier `velo.log` |

Points notables :

- **Relevés en double évités** : `velo collect` n'enregistre pas un relevé si l'API n'a pas changé depuis le précédent (`last_updated` identique).
- **Périodes de collecte** : deux relevés séparés de plus de 3 × l'intervalle de collecte appartiennent à deux périodes différentes.
- **Données périmées signalées** : `velo status` avertit si les fichiers statiques ont plus de 7 jours (réglable).
- **Stations hors service exclues** des calculs de `velo query`, comme dans `velo alerts`.
- **Erreurs lisibles** : une erreur réseau ou une donnée invalide affiche un message court ; la trace complète va dans `velo.log`.

---

## Initialisation du projet

### Prérequis

- **Python 3.14** ou plus récent
- **[uv](https://docs.astral.sh/uv/)** (gestionnaire de projet Python)
- Une connexion internet (pour interroger l'API V'Lille)

### Installation

```powershell
git clone https://github.com/natek-code/projet-velo.git
```

```powershell
cd projet-velo
```

```powershell
uv sync
```

`uv sync` crée l'environnement virtuel `.venv` et installe les dépendances (`requests`, `pyyaml`, `rich`, `console`). La commande `velo` est alors disponible via `uv run velo`.

### Première configuration

```powershell
uv run velo init
```

Cette commande :

1. crée le fichier de configuration `~/.config/velo/config.yaml` ;
2. crée le dossier de données `~/.local/share/velo/` ;
3. télécharge `station_information.json`, `system_information.json` et `vehicle_types.json` dans `~/.local/share/velo/vlille/`.

Sous Windows, `~` correspond à `C:\Users\<utilisateur>`.

Si la configuration existe déjà, `velo init` ne fait rien. Pour la recréer :

```powershell
uv run velo init --force
```

> ⚠️ Toutes les commandes (sauf `init`) ont besoin de `config.yaml`. S'il manque, `velo` s'arrête avec : `Erreur critique : configuration introuvable : ... Lancez velo init.`

---

## Commandes

Toutes les commandes s'écrivent `uv run velo <commande>` (ou `velo <commande>` si l'environnement `.venv` est activé).

### Option globale

| Option | Effet |
|---|---|
| `--log-level {DEBUG,INFO,WARNING,ERROR,CRITICAL}` | Niveau des messages (remplace `logging.level` de `config.yaml`). Se place **avant** la commande. |

```powershell
uv run velo --log-level DEBUG status
```

### `velo init [--force]`

Crée la configuration, les dossiers et télécharge les données statiques. `--force` écrase une configuration existante.

### `velo refresh`

Met à jour les données statiques du réseau (liste des stations, etc.). À lancer quand `velo status` signale des données trop anciennes.

### `velo status`

Résumé de l'état du réseau en temps réel.

### `velo station list`

Liste toutes les stations (identifiant + nom), triées par identifiant.

### `velo station search <texte>`

Cherche les stations dont le nom correspond au texte. Le texte est une expression régulière, sans tenir compte des majuscules.

```powershell
uv run velo station search gare
```

```powershell
uv run velo station search "^Lille"
```

### `velo favorites [add <id> | remove <id>]`

| Commande | Effet |
|---|---|
| `velo favorites` | Affiche les favoris avec vélos et places libres en temps réel |
| `velo favorites add 25` | Ajoute la station 25 (10 favoris maximum) |
| `velo favorites remove 25` | Retire la station 25 |

Les favoris sont stockés dans `~/.local/share/velo/vlille/favorites.json`.

### `velo alerts [--low-bikes N] [--low-docks N]`

Liste les stations :

- **hors service** (non installée, ne loue pas ou ne reprend pas de vélos) ;
- **vides ou presque** : `N` vélos ou moins (défaut : 2) ;
- **pleines ou presque** : `N` places libres ou moins (défaut : 2).

```powershell
uv run velo alerts --low-bikes 0 --low-docks 0
```

### `velo dashboard [--refresh SECONDES]`

Tableau de bord en direct : résumé, favoris et les trois colonnes d'alertes, avec compte à rebours avant la prochaine mise à jour. Intervalle minimum : **60 s** (une valeur plus petite est remplacée par 60 avec un avertissement). `Ctrl+C` pour quitter.

### `velo collect [--interval SECONDES] [--duration DUREE | --until "AAAA-MM-JJ HH:MM" | --once]`

Enregistre l'état de toutes les stations dans `~/.local/share/velo/vlille/history/AAAA-MM-JJ.csv`.

| Option | Effet |
|---|---|
| `--interval 120` | Un relevé toutes les 120 s (minimum 60, défaut : `collect.interval_seconds`) |
| `--duration 3h` | S'arrête après 3 h (formats : `3h`, `90m`, `120s`) |
| `--until "2026-12-10 18:00"` | S'arrête à cette date et heure |
| `--once` | Un seul relevé puis s'arrête |

Sans option d'arrêt, la collecte tourne jusqu'à `Ctrl+C`. Les options `--duration`, `--until` et `--once` ne peuvent pas être combinées.

Colonnes du CSV : `timestamp, station_id, bikes, docks, is_installed, is_renting, is_returning, last_reported`.

### `velo history [--from AAAA-MM-JJ] [--to AAAA-MM-JJ]`

Affiche les périodes de collecte : numéro, début, fin, durée et nombre de relevés.

### `velo query`

Analyse l'historique collecté.

| Option | Effet |
|---|---|
| `--metric M [M ...]` | Métriques : `avg_bikes` (vélos moyens), `avg_docks` (places moyennes), `empty_rate` (% de relevés vides), `full_rate` (% de relevés pleins). Défaut : toutes. Le tri se fait sur la **première**. |
| `--date AAAA-MM-JJ` | Un seul jour |
| `--from` / `--to` | Plage de dates (`"AAAA-MM-JJ"` ou `"AAAA-MM-JJ HH:MM"`). Ne se combine pas avec `--date`. |
| `--period N [N ...]` | Numéro(s) de période (voir `velo history`) |
| `--days` | `weekdays`, `weekend` ou une liste : `lun,mar,...` ou `mon,tue,...` |
| `--hours D-F` | Plage horaire, de l'heure D incluse à l'heure F exclue (ex. `7-9`) |
| `--station ID` | Une seule station |
| `--by` | Regroupement : `station`, `hour`, `weekday` ou `day` |
| `--top N` | N'affiche que les N premiers résultats |

Exemples :

```powershell
uv run velo query --metric empty_rate --by station --top 10
```

```powershell
uv run velo query --metric avg_bikes --days weekdays --hours 7-9 --by hour
```

```powershell
uv run velo query --station 25 --by weekday
```

---

## Configuration

Fichier : `~/.config/velo/config.yaml` (créé par `velo init`).

```yaml
network:
  name: V'Lille
  gbfs_url: https://media.ilevia.fr/opendata/gbfs.json
data:
  folder: ~/.local/share/velo     # chemin complet écrit par velo init
refresh:
  max_age_days: 7                 # au-delà : avertissement dans velo status
collect:
  interval_seconds: 120           # minimum 60
alerts:
  low_bikes: 2                    # 2 vélos ou moins : presque vide
  low_docks: 2                    # 2 places ou moins : presque pleine
dashboard:
  refresh_seconds: 60             # minimum 60
logging:
  level: INFO                     # DEBUG, INFO, WARNING, ERROR ou CRITICAL
```

Les options de la ligne de commande (`--low-bikes`, `--refresh`, `--interval`, `--log-level`) sont prioritaires sur ce fichier.

Fichiers créés dans le dossier de données :

```
~/.local/share/velo/
├── velo.log                      # journal (1 Mo max, 3 sauvegardes)
└── vlille/
    ├── station_information.json
    ├── system_information.json
    ├── vehicle_types.json
    ├── favorites.json
    └── history/
        └── 2026-12-10.csv        # un fichier par jour de collecte
```

---

## Tests

Les tests sont dans `src/projet_velo/test/test.py` et utilisent **pytest**. Les appels à l'API sont simulés (`unittest.mock`) : **les tests ne demandent pas de connexion internet**.

> Les modules lisent `config.yaml` au chargement : lancez `velo init` une fois avant les tests.

### Lancer les tests

```powershell
uv run --with pytest pytest src/projet_velo/test/test.py -v
```

### Ce qui est testé

| Test | Vérifie |
|---|---|
| `test_recuperation_statuts_succes` | Lecture du flux GBFS puis du flux `station_status` |
| `test_recuperation_statuts_flux_introuvable` | `ValueError` si le flux `station_status` n'existe pas |
| `test_calcul_statut` | Comptage des stations, en service, vides, pleines, vélos et places |
| `test_station_recherche` | Recherche trouvée, recherche sans résultat, expression régulière invalide |
| `test_favoris_ajout_et_suppression` | Ajout, refus des doublons, suppression, limite de 10 favoris |
| `test_calcul_alertes` | Stations hors service / vides / pleines, et seuil `--low-bikes` |
| `test_calculer_fin_valide` (×2) | Durées `3h` et `90m` |
| `test_calculer_fin_invalide` (×2) | Durée `abc` refusée, date `--until` passée refusée |
| `test_sauvegarder_releve_csv` | En-tête et contenu d'une ligne du CSV |
| `test_calculer_periodes` | Découpage des relevés en périodes |
| `test_lire_heures_valides` / `_invalides` (×3) | Plage `7-9` acceptée, `9-7` et `matin` refusées |
| `test_valeur_metrique` | Calcul de `avg_bikes`, `avg_docks`, `empty_rate`, `full_rate` |

### Résultat attendu

```
16 passed in 1.83s
```

### Tests manuels conseillés

| Commande | Résultat attendu |
|---|---|
| `uv run velo station search "[invalide"` | `Erreur : expression régulière invalide : [invalide` |
| `uv run velo collect --interval 30 --once` | `Erreur : l'intervalle minimum est de 60 secondes (reçu : 30).` |
| `uv run velo collect --duration abc` | `Erreur : Format de durée invalide (exemples : 3h, 90m, 120s).` |
| `uv run velo favorites add 99999` | `Erreur : l'id de la station n'existe pas : 99999` |
| `uv run velo favorites remove 25` (pas en favori) | `Erreur : l'id de cette station n'est pas dans la liste de vos favoris : 25` |
| `uv run velo query --hours 9-7` | `Erreur : plage horaire invalide : l'heure de début doit être inférieure à celle de fin.` |
| `uv run velo query --date 2026-12-04 --from 2026-12-01` | `Erreur : --date ne peut pas être combiné avec --from ou --to.` |
| `uv run velo history --from 2026-12-10 --to 2026-12-01` | `Erreur : --from doit être antérieur ou égal à --to.` |
| `uv run velo dashboard --refresh 10` | `Avertissement : rafraîchissement de 10 s trop court : 60 s utilisées.` |
| `uv run velo collect --once` (sans internet) | `Erreur : collecte impossible ...` puis `Bilan : 0 relevé(s)` |

---

## Résultats attendus

Les chiffres ci-dessous sont des **exemples** : ils changent à chaque instant selon l'état réel du réseau.

### `velo init`

```
Configuration créée : C:\Users\<utilisateur>/.config/velo/config.yaml
Dossier de données créé : C:\Users\<utilisateur>/.local/share/velo/
Connexion à V’Lille : OK  267 station
```

### `velo status`

```
V'Lille - données du 10/12/2026 à 08:30:12

Stations en service 262 / 267 hors service 5
         vides 31 pleines 12
Vélos disponibles 1843 places libres 3120
      taux de remplissage 59%
```

### `velo station search gare`

```
25     Gare Lille Flandres
82     Gare Lille Europe
97     La Madeleine Gare
219    Gare Jean Lebas
242    Tourcoing gare
317    Gare d'eau
```

### `velo favorites add 25` puis `velo favorites`

```
[08:31:02] Station 25 ajoutée aux favoris (1/10).
```

```
ID  Station                   Velos Places
25  Gare Lille Flandres       4     26
```

Sans favori :

```
Liste des favoris vide, vous pouvez en ajouter via velo favorites add 'id_station'
```

### `velo alerts`

```
V'Lille - alertes du 10/12/2026 à 08:32
Hors service (1) 27 Cormontaigne
Vide ou presque (2) 43 Theatre Sebastopol (0), 51 JB Lebas (1)
Pleine ou presque (1) 82 Gare Lille Europe (1 place)
```

Si aucune station n'est concernée : `Aucune alerte.`

### `velo dashboard`

Un écran en direct découpé en panneaux :

- **en haut** : nom du réseau, date et heure des données, compte à rebours avant la prochaine actualisation ;
- **au milieu** : panneau **Résumé** (stations en service, hors service, vides, pleines, taux de remplissage) et panneau **Favoris** ;
- **en bas** : trois colonnes **Hors service (N)**, **Vide ou presque (N)**, **Pleine ou presque (N)**.

### `velo collect --duration 10m`

```
[08:40:00] Démarrage de la collecte, intervalle 120 s (Ctrl+C pour arrêter)...
[08:40:01] Relevé #1 enregistré (267 stations).
[08:42:01] Relevé #2 enregistré (267 stations).
[08:44:01] Relevé ignoré (données inchangées).
...
Bilan : 4 relevé(s) | Début : 10/12/2026 08:40:01 | Fin : 10/12/2026 08:48:01
```

### `velo history`

```
Historique V'Lille : 2 période(s), 3 relevé(s)

  #  Début             Fin                  Durée  Relevés
  1  03/12/2026 08:36  03/12/2026 08:38     2 min        2
  2  04/12/2026 14:56  04/12/2026 14:56     0 min        1
```

Sans historique :

```
Aucun historique enregistré pour V'Lille.
Lancez `velo collect` pour commencer à enregistrer l'évolution du réseau.
```

### `velo query --metric empty_rate --by station --top 3`

```
[08:29:54] Avertissement : la sélection comporte des interruptions.
Données : périodes 1, 2 - 3 relevés

Station                  empty_rate  Relevés
43 Theatre Sebastopol         100 %        3
51 JB Lebas                   100 %        3
73 St Maurice Pellevoisin     100 %        3
```

L'avertissement « interruptions » apparaît quand la sélection couvre plusieurs périodes de collecte séparées.

---

## Structure du projet

```
projet-velo/
├── pyproject.toml            # dépendances et commande `velo`
├── uv.lock
├── .python-version           # 3.14
└── src/projet_velo/
    ├── main.py               # lecture des arguments et choix de la commande
    ├── functions.py          # config, appels à l'API GBFS, lecture des stations
    ├── velo_init.py          # velo init
    ├── velo_refresh.py       # velo refresh
    ├── velo_status.py        # velo status
    ├── velo_station.py       # velo station list / search
    ├── velo_favorites.py     # velo favorites
    ├── velo_alerts.py        # velo alerts
    ├── dashboard.py          # velo dashboard
    ├── velo_collect.py       # velo collect
    ├── velo_history.py       # velo history
    ├── velo_query.py         # velo query
    ├── velo_logging.py       # messages console + fichier velo.log
    └── test/
        └── test.py           # tests pytest
```

---

## Dépannage

| Problème | Solution |
|---|---|
| `configuration introuvable ... Lancez velo init.` | Lancer `uv run velo init` |
| `liste des stations indisponible ... lancez velo refresh.` | Lancer `uv run velo refresh` |
| `... date de N jours (maximum 7) : lancez velo refresh.` | Données statiques trop anciennes : `uv run velo refresh` |
| `réseau indisponible : ... CERTIFICATE_VERIFY_FAILED` | Un antivirus ou un proxy intercepte HTTPS. Essayer sur un autre réseau ou désactiver l'analyse HTTPS de l'antivirus. |
| `uv` n'arrive pas à télécharger les paquets (`invalid peer certificate`) | Ajouter `--system-certs` : `uv sync --system-certs` |
| Besoin de plus de détails sur une erreur | `uv run velo --log-level DEBUG <commande>` ou lire `~/.local/share/velo/velo.log` |
