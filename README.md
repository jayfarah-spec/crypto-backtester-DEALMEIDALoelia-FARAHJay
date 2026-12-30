# Crypto-backtester

**Loélia De Almeida et Jay Farah** · M2 Ingénierie économique et financière · Université Paris Dauphine

Le projet simule des portefeuilles de cryptomonnaies cotées en USDT sur Binance. Toutes les stratégies sont acheteuses et intégralement investies. Un seul appel, `run_backtest(params)`, reçoit un dictionnaire et renvoie un objet `BacktestResult`.

L’indice de marché, les indices thématiques et les stratégies quantitatives partagent le même moteur. On peut les combiner. Par exemple, `DEFI_MOMENTUM` part de la catégorie DeFi de CoinGecko, sélectionne les 20 plus fortes capitalisations éligibles, retient les 5 meilleurs rendements sur 90 jours et investit 20 % sur chacun.

## Installation et reproduction

Depuis le dossier qui contient `pyproject.toml`, avec Python 3.10 ou plus récent, créer un environnement dédié. Les résultats ci-dessous ont été obtenus avec Python 3.12.2 et pandas 3.1.2.

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest -q
python -m crypto_backtester
python sensitivity.py
```

Sous Windows, utiliser `py -m venv venv` puis `venv\Scripts\activate` dans l’invite de commandes. Les commandes suivantes sont identiques.

Après installation, les tests, les dix simulations et l’étude de sensibilité fonctionnent hors ligne. Les fichiers d’entrée sont dans `data/`. Les résultats sont recréés dans `output/`. Les graphiques de référence sont dans `docs/`.

```python
from crypto_backtester import run_backtest
from crypto_backtester.scenarios import MOMENTUM

result = run_backtest(MOMENTUM)
print(result)
result.to_csv("output/momentum")
```

## Résultats

Les dix simulations utilisent une base 100, un rebalancement mensuel, un historique minimal de 90 jours, un taux sans risque nul et des frais de 0,1 % du montant négocié à l’achat comme à la vente. Les mesures de volatilité et de Sharpe sont annualisées sur 365 jours. Le drawdown maximal indique la perte relative maximale depuis un sommet.

Les poids sont calculés la veille de chaque ordre. **Les quatre simulations thématiques sont rétrospectives.** Le seul relevé de composition disponible date du 28 décembre 2026. La mention « thème fixe » sur les graphiques signale cette limite. La colonne `universe` de `comparison.csv` distingue les listes explicites (`fixed`), les thèmes fixes (`snapshot`) et les compositions datées (`historical`).

### Du 1er janvier 2024 au 27 décembre 2026

| Scénario | Rendement total | Rendement annualisé | Volatilité | Sharpe | Drawdown maximal |
|---|---:|---:|---:|---:|---:|
| `bitcoin_2024` | +11,4 % | +3,7 % | 48,4 % | 0,317 | 65,4 % |
| `equal_weight_2024` | −53,3 % | −22,5 % | 66,6 % | −0,046 | 80,3 % |
| `momentum` | −57,6 % | −25,0 % | 63,9 % | −0,127 | 77,2 % |
| `moving_average` | −45,4 % | −18,3 % | 65,3 % | 0,019 | 70,0 % |
| `layer_1_low_volatility` | −3,2 % | −1,1 % | 51,8 % | 0,237 | 71,3 % |

![Portefeuilles en base 100 sur la période 2024–2026](docs/track_records_2024-01-01_2026-12-27.png)

**Que rapporte la sélection des actifs ?** Sur le même univers, le momentum perd 4,3 points de plus que la référence équipondérée. Les moyennes mobiles font mieux que cette référence de 7,9 points. La composition de Layer 1 diffère. On ne peut donc pas attribuer l’écart à la seule pondération inverse de la volatilité.

La référence équipondérée compte **24 candidats**. Elle investit sur les **22** éligibles au 1er janvier 2024. POL porte ce nombre à **23** au 1er janvier 2025 et GRAM à **24** au 1er octobre 2026. Leurs premières clôtures dans le fichier sont respectivement le 13 septembre 2024 et le 2 juillet 2026. Le moteur attend 90 jours complets et la prochaine date de décision.

### Du 1er janvier au 27 décembre 2026

| Scénario | Rendement total | Rendement annualisé | Volatilité | Sharpe | Drawdown maximal |
|---|---:|---:|---:|---:|---:|
| `bitcoin_2026` | −44,6 % | −45,0 % | 49,7 % | −0,952 | 55,6 % |
| `market_index` | −46,4 % | −46,9 % | 52,0 % | −0,952 | 57,2 % |
| `ai_index` | −25,5 % | −25,8 % | 76,6 % | −0,004 | 57,6 % |
| `defi_equal_index` | −25,7 % | −26,0 % | 63,3 % | −0,157 | 53,3 % |
| `defi_momentum` | −36,6 % | −37,0 % | 68,2 % | −0,327 | 60,9 % |

![Portefeuilles en base 100 sur la période 2026](docs/track_records_2026-01-01_2026-12-27.png)

**Poids cibles et poids effectifs.** Dans l’indice de marché, la cible d’ETH est de 30 % le 1er juillet. Les quantités restent fixes et le poids effectif monte à 33,08 % le 28 juillet. Le 1er août, le rebalancement le ramène à 30 %. Un plafond vérifié à chaque décision laisse donc subsister un risque de concentration entre les dates de décision.

**Effet d’une chute individuelle.** Le 21 juillet 2026, DEXE perd 82,5 %. La veille, son poids vaut 13,2 % dans l’indice DeFi équipondéré et 27,3 % dans DeFi momentum. Les deux portefeuilles perdent respectivement 7,9 % et 22,4 % ce jour-là. Le second retient cinq actifs, le premier dix. Leur écart mêle donc sélection et concentration.

L’indice IA affiche la perte totale la plus faible du groupe et la volatilité la plus élevée. Les poids cibles cumulés de NEAR et ICP s’étendent de 35,50 % à 45,67 %. Leurs poids effectifs cumulés vont de 30,42 % à 56,34 %. Ces deux actifs illustrent aussi le caractère large du classement thématique.

### Sensibilité du momentum

La commande `python sensitivity.py` recalcule les résultats suivants sur la période 2024–2026. La première grille garde le rebalancement mensuel et 90 jours d’historique minimal pour comparer les signaux sur un même univers éligible.

| Fenêtre de calcul | 3 actifs | 5 actifs | 10 actifs |
|---|---:|---:|---:|
| 30 jours | −48,7 % | −58,8 % | −61,4 % |
| 60 jours | −54,0 % | −64,8 % | −64,6 % |
| 90 jours | −59,6 % | **−57,6 %** | −63,3 % |

| Fréquence | Momentum 90 jours, 5 actifs | Même stratégie sans frais | Univers équipondéré avec frais |
|---|---:|---:|---:|
| Quotidienne | −65,2 % | −57,4 % | −52,9 % |
| Hebdomadaire | −59,6 % | −56,8 % | −51,5 % |
| Mensuelle | **−57,6 %** | −56,4 % | −53,3 % |
| Trimestrielle | −8,6 % | −7,1 % | −53,5 % |

La fréquence quotidienne coûte environ 7,8 points de rendement au momentum contre 1,2 point pour la fréquence mensuelle. Le résultat trimestriel dépend fortement d’une période précise. **Entre les clôtures du 1er octobre et du 31 décembre 2024**, le portefeuille trimestriel gagne 128,4 % et le mensuel 41,4 %. Sur ces mêmes bornes, les prix de XLM et XRP sont multipliés respectivement par 3,54 et 3,49. La stratégie mensuelle vend ces deux actifs le 1er novembre et les reprend le 1er décembre.

Si l’on retire cette séquence de rendements en divisant le facteur de croissance total par celui de la sous-période, les performances restantes atteignent −60,0 % et −70,0 % respectivement. Ce calcul décompose le résultat observé. Il ne simule pas de nouvelles décisions. Choisir la fréquence trimestrielle sur la seule base de ce classement exposerait au surapprentissage. La configuration de référence reste mensuelle, avec 90 jours et cinq actifs.

## Configurer une simulation

Le moteur lit les entrées de `src/crypto_backtester/scenarios.py`. On peut aussi l’appeler depuis tout autre script. L’exemple ci-dessous combine un thème, deux filtres successifs, une pondération et un plafond.

```python
from crypto_backtester import run_backtest

params = {
    "start_date": "2026-01-01",
    "end_date": "2026-12-27",
    "universe": {"theme": "decentralized-finance-defi", "membership": "snapshot", "exclude": ["BNSOL"]},
    "strategy": {
        "filters": [
            {"signal": {"name": "market_cap"}, "top_n": 20},
            {"signal": {"name": "momentum", "lookback": 90}, "top_n": 5},
        ],
        "weighting": {"name": "inverse_volatility", "lookback": 60},
        "constraints": [{"name": "max_weight", "max_weight": 0.25}],
    },
    "rebalancing": "monthly",
    "initial_value": 100,
    "min_history_days": 90,
    "missing_market_cap": "exclude",
    "risk_free_rate": 0.0,
    "fee_rate": 0.001,
    "data": {"name": "csv", "folder": "data"},
}
result = run_backtest(params)
print(result)
print(result.exclusions.query("reason == 'missing_market_cap'"))
```

| Clé | Valeurs admises | Défaut |
|---|---|---|
| `start_date`, `end_date` | Dates incluses au format AAAA-MM-JJ, au moins deux rendements et dernière clôture antérieure au jour UTC courant | Obligatoires |
| `universe` | `tickers` pour une liste de symboles ou `theme` pour une catégorie CoinGecko. `exclude` retire des symboles présents dans cet univers | Obligatoire |
| `universe.membership` | Pour un thème uniquement. `historical` utilise le dernier relevé connu au jour du signal. `snapshot` utilise la composition la plus récente sur toute la période. | `historical` |
| `strategy.filters` | Liste ordonnée de couples `signal` et `top_n`. Une liste vide garde tout l’univers éligible | Obligatoire |
| `strategy.weighting` | Une règle de pondération | Obligatoire |
| `strategy.constraints` | Liste de contraintes appliquées dans l’ordre | `[]` |
| `rebalancing` | `daily`, `weekly`, `monthly` ou `quarterly` | Obligatoire |
| `data` | `name` vaut `csv` ou `api`. `folder` désigne le dossier de lecture ou de sauvegarde | Obligatoire |
| `initial_value` | Capital de départ strictement positif | `100` |
| `min_history_days` | Entier positif ou nul, au moins égal à la plus grande fenêtre demandée | `90` |
| `missing_market_cap` | `raise` arrête le calcul. `exclude` écarte et journalise l’actif pour la date considérée | `raise` |
| `risk_free_rate` | Taux annuel effectif en décimal, strictement supérieur à −1 | `0.0` |
| `fee_rate` | Part du montant échangé, de 0 inclus à 0,5 exclu | `0.0` |

| Composant | Noms et paramètres |
|---|---|
| Signal | `market_cap`, `momentum` avec `lookback` ≥ 1, `low_volatility` avec `lookback` ≥ 2, `moving_average` avec `1 ≤ short_window < long_window` |
| Pondération | `equal`, `market_cap`, `inverse_volatility` avec `lookback` ≥ 2 |
| Contrainte | `max_weight` avec un plafond `max_weight` strictement positif et inférieur ou égal à 1 |

La meilleure note est la plus élevée. Le momentum calcule le rendement sur la fenêtre. La faible volatilité prend l’opposé de l’écart-type des rendements. Le signal de tendance divise la moyenne mobile courte par la longue et soustrait 1. Les égalités sont départagées par ordre alphabétique du symbole. Si moins de N actifs sont éligibles, tous sont retenus. Une sélection vide lève une exception.

### Trois familles avec le même point d’entrée

```python
from crypto_backtester import run_backtest
from crypto_backtester.scenarios import MARKET_INDEX, AI_INDEX, MOMENTUM

for config in (MARKET_INDEX, AI_INDEX, MOMENTUM):
    result = run_backtest(config)
    print(result.metrics)

# Même thème IA et même sélection, mais des poids égaux.
ai_equal = {
    **AI_INDEX,
    "strategy": {**AI_INDEX["strategy"], "weighting": {"name": "equal"}},
}
print(run_backtest(ai_equal))
```

La commande globale crée un fichier `comparison.csv` et un graphique par couple de dates identiques. Les courbes sont ramenées en base 100 pour le graphique. Chaque appel à `result.to_csv(dossier)` écrit cinq fichiers.

| Fichier | Contenu |
|---|---|
| `track_record.csv` | Valeur quotidienne, en base 100 par défaut |
| `target_weights.csv` | Poids cibles à chaque rebalancement |
| `effective_weights.csv` | Poids réellement détenus après les éventuels ordres de chaque jour |
| `metrics.csv` | Les cinq indicateurs en décimales, avec le Sharpe sans unité |
| `exclusions.csv` | Date du signal (veille de l’ordre), symbole et motif de chaque exclusion avant les filtres |

## Sources et limites de l’historique

Les CSV fournis correspondent à la collecte du 28 décembre 2026. Le panel couvre 222 actifs. Les prix vont du 1er juillet 2023 au 27 décembre 2026. La première date avec des capitalisations utilisables est le 29 décembre 2025. Le premier ordre qui exploite ces données peut donc avoir lieu le 30 décembre 2025. Les simulations qui en ont besoin commencent au 1er janvier 2026.

| Source | Appel ou point d’accès | Fichier |
|---|---|---|
| Binance | `get_historical_klines`, intervalle journalier, clôture à l’indice 4, dates UTC, pagination par `python-binance` | `prices.csv` |
| CoinGecko | `/exchanges/binance/tickers`, pagination et sélection de la contrepartie USDT | `coins.csv` |
| CoinGecko | `/coins/categories/list` | `theme_list.csv` |
| CoinGecko | `/coins/markets` avec `category`, intersection avec les paires Binance via `coin_id` | `themes.csv` |
| CoinGecko | `/coins/{id}/market_chart`, série historique `market_caps` en USD | `market_caps.csv` |

**Indice de marché 2026.** Les 24 candidats correspondent aux 24 plus grandes capitalisations du panel CoinGecko fourni au 31 décembre 2025. Un test recalcule ce classement et vérifie les identifiants. La liste reste fixe. À chaque rebalancement, le moteur reclasse les actifs éligibles selon les capitalisations de la veille, retient les dix premiers, pondère au prorata et plafonne chaque poids à 30 %. Il s’agit d’un indice sur cet échantillon de 222 actifs. Il ne couvre pas toutes les cotations mondiales.

**Étude quantitative 2024.** La fenêtre de capitalisation gratuite ne couvre pas 2024. La liste initiale s’appuie sur le [classement archivé du 1er janvier 2024](https://coinmarketcap.com/historical/20240101/), hors stablecoins et sous réserve de la correspondance avec Binance. Cette liste explicite figure dans le dictionnaire. Elle sert de périmètre commun aux trois stratégies comparées. Le classement est daté du premier jour d’exécution, après le premier signal. Cette sélection est donc rétrospective. La liste a aussi été adaptée aux symboles encore disponibles dans la collecte. Aucune valeur de capitalisation externe n’entre dans les signaux ni dans les poids. Le contrôle des symboles utilise le fichier CoinGecko `coins.csv`. Les prix et calculs de cette étude proviennent de Binance.

**Exemple entièrement Binance et CoinGecko.** `AI_INDEX` part du thème `artificial-intelligence` sans liste manuelle. Les trois thèmes disponibles hors ligne sont `artificial-intelligence`, `decentralized-finance-defi` et `layer-1`. Pour la DeFi, BNSOL est retiré explicitement afin d’éviter l’exposition à une représentation stakée de SOL.

### Compositions datées et biais de survivance

Chaque ligne de `themes.csv` contient `date,theme,ticker`. Une date représente le jour de disponibilité du relevé en temps universel. Chaque relevé doit lister **tous** les membres du thème à cette date, y compris les actifs qui disparaîtront plus tard. Il faut conserver leurs prix jusqu’à la vente et leurs anciens identifiants dans `coins.csv` si ce fichier est fourni.

- Par défaut, `{"theme": "layer-1"}` utilise la dernière composition disponible à la date du signal. Si le premier relevé est trop récent, le moteur lève `MissingDataError`. Il ne reprend jamais une composition future dans ce mode.
- Dans les quatre exemples fournis, `"membership": "snapshot"` autorise explicitement l’étude rétrospective du groupe observé le 28 décembre 2026. Cela permet de comparer des règles sur les mêmes actifs, avec un biais de survivance possible. Aucun historique de catégories n’a été inventé.

Pour constituer une archive, importer `ApiDataSource` depuis `crypto_backtester.market_data` et appeler `ApiDataSource("output/api_data").load_theme_tickers("layer-1")` à chaque date de collecte. Un nouveau relevé du même jour remplace le précédent. Les autres dates sont conservées. Chaque nouvelle collecte de thèmes actualise aussi les paires Binance tout en conservant les anciens identifiants. Les modes API et CSV lisent ces relevés locaux pour les simulations historiques. Une collecte du jour ne renseigne pas les dates passées.

### Utilisation des API

Pour une nouvelle collecte, remplacer la valeur de la clé `data` par `{"name": "api", "folder": "output/api_data"}`. Pour relire les mêmes observations, remplacer `api` par `csv` en gardant ce dossier. Le script `python download_data.py` sert à compléter le jeu d’exemple. Une nouvelle collecte à une autre date ne permet pas de retrouver toutes les observations anciennes de CoinGecko. Conserver les CSV fournis pour reproduire les résultats.

La source utilise les points d’accès publics sans clé. Elle espace les requêtes CoinGecko de 13 secondes. En cas de limitation HTTP 429, `@retry` attend 60 secondes et limite le nombre total de tentatives à trois. Les autres erreurs API et les réponses mal formées lèvent `ApiError`. Une colonne téléchargée est enregistrée avant de passer à la suivante. En cas de mise à jour partielle, seule une observation déjà sauvegardée pour **le même symbole à la même date** peut compléter une case vide. La tranche renvoyée et celle du cache fusionné concordent. Un nouveau dossier isole une collecte indépendante.

Si Binance ne renvoie aucun cours, le programme vérifie la première date de cotation. Si elle est postérieure à la période demandée, il enregistre cette date dans `listings.csv` et garde les cours absents. Une série vide pour un actif déjà coté provoque une erreur. La relecture des CSV applique la même distinction.

### Règles d’éligibilité

- À chaque décision, l’actif doit avoir une clôture ce jour-là et pour chacun des `min_history_days` jours précédents. Un actif trop récent est journalisé avec le motif `insufficient_history`. La liste conserve ainsi les actifs qui ne seront cotés que plus tard. Leurs prix futurs restent hors du calcul.
- Un symbole inconnu, une colonne vide sans preuve de cotation tardive, un trou dans les cours nécessaires après la première cotation ou un prix renseigné nul, négatif ou infini entraînent une `MissingDataError`. Les contrôles sont communs aux stratégies.
- Une stratégie qui utilise la capitalisation ne peut pas commencer avant l’historique disponible. `MarketCapHistoryError` s’applique aussi en mode `exclude`. Le moteur ne remplace jamais une valeur passée par la capitalisation actuelle.
- À la date de sélection, une capitalisation manquante, nulle, négative ou infinie pour un candidat ayant assez de prix déclenche par défaut `MissingDataError`. Les trois scénarios IA et DeFi activent explicitement `exclude`. Pour l’IA, trois couples date-actif sont écartés et, pour chacun des deux scénarios DeFi, cinq sont écartés avec le motif `missing_market_cap`. L’éligibilité est réexaminée à la décision suivante. Les exclusions statiques demandées par l’utilisateur et les actifs simplement classés au-delà du top N ne sont pas des anomalies de données.

## Choix de modélisation financière

1. **Chronologie.** Les ordres sont exécutés à la clôture du premier jour du test, puis au début de chaque période civile, le lundi pour une semaine. Pour un ordre exécuté le jour J, les prix, les capitalisations et les signaux sont arrêtés à J−1. Le moteur charge donc un jour de plus avant le début du test. Pour acheter le 1er janvier avec 90 jours d’historique, il faut 91 clôtures se terminant le 31 décembre. Les anciennes positions bénéficient de la variation de J−1 à J. Les nouvelles positions ne commencent à produire un rendement qu’entre J et J+1. Les ordres sont simulés en poids cibles, au cours de clôture de J.
2. **Poids.** La pondération inverse de la volatilité normalise les inverses des écarts-types journaliers. Une volatilité nulle rend cette pondération impossible. Le plafond redistribue les excédents au prorata des autres poids, autant de fois que nécessaire. Si le nombre d’actifs multiplié par le plafond est inférieur à 1, `ConstraintError` signale l’impossibilité. Les poids sont contrôlés après la pondération et après chaque contrainte.
3. **Quantités.** Entre deux transactions, les quantités restent fixes et les poids évoluent avec les prix. Les quantités sont fractionnaires. Avec un capital de 100 et des achats en unités entières, une position en bitcoin serait souvent arrondie à zéro. Un poids de 30 % au rebalancement n’implique donc pas 30 % chaque jour.
4. **Frais.** Le montant échangé est la somme des écarts absolus entre valeurs cibles avant frais et valeurs détenues. Les frais réduisent le capital investi. On conserve la base initiale avant le premier achat. Son coût apparaît dans le premier rendement. Ensuite, chaque point de clôture est net des frais du jour, y compris si le dernier jour est une date de transaction. Il n’y a pas de liquidation forcée.

Un exemple à deux actifs illustre la convention. À parts égales, 100 investis avec 1 % de frais laissent 99. Si A double et B reste stable, la valeur avant la remise à 50/50 est 148,50. Rééquilibrer échange 49,50 et coûte 0,495. La valeur de clôture est donc **148,005**. Ce cas est testé dans `tests/test_invariants.py`.

### Indicateurs

Pour `n` rendements journaliers et `n + 1` valeurs de portefeuille, avec 365 jours par an, les formules de `analytics/stats.py` sont les suivantes.

| Mesure | Calcul |
|---|---|
| Rendement journalier | `r[t] = V[t] / V[t-1] - 1` |
| Rendement total | `V[n] / V[0] - 1` |
| Rendement annualisé composé | `(V[n] / V[0]) ** (365 / n) - 1` |
| Volatilité annualisée | `stdev(r) * sqrt(365)`, avec l’écart-type d’échantillon |
| Taux sans risque journalier | `rf_j = (1 + risk_free_rate) ** (1 / 365) - 1` |
| Sharpe annualisé | `sqrt(365) * (mean(r) - rf_j) / stdev(r)` |
| Drawdown maximal | Maximum de `1 - V[t] / max(V[0:t+1])`, exprimé en perte positive |

Le rendement composé décrit la croissance du capital sur toute la période. Le Sharpe rapporte la moyenne arithmétique des excès de rendement journaliers à leur volatilité. La fréquence du numérateur et celle du dénominateur sont ainsi cohérentes. Le taux journalier est constant, donc le soustraire ne modifie pas l’écart-type. Une volatilité nulle donne un Sharpe indéfini (`NaN`). Une moyenne journalière positive peut coexister avec une perte cumulée, comme pour les moyennes mobiles.

## Architecture et méthodes issues des séances de POO

| Module | Responsabilité | Choix de conception |
|---|---|---|
| `config.py` | Valider le dictionnaire avant le chargement | Constructeur alternatif `from_dict`, copie des structures imbriquées et contrôles dans `__post_init__` |
| `market_data/` | Charger les séries, vérifier le format et borner les dates | Deux implémentations du même contrat abstrait `DataSource` et lecture CSV commune |
| `strategy/` | Sélectionner, pondérer et contraindre | `Strategy` assemble des objets issus des classes abstraites `Signal`, `Weighting` et `Constraint` |
| `backtest/engine.py` | Ordonner les décisions, appliquer les règles d’éligibilité | Même boucle pour toutes les stratégies |
| `backtest/portfolio.py` | Suivre les quantités, la valeur et les poids | Les opérations qui modifient les positions sont regroupées dans `Portfolio` |
| `backtest/result.py` | Exposer les résultats | `@property` pour les indicateurs, `__str__` pour l’affichage et `to_csv` pour l’export |
| `analytics/` | Calculer les indicateurs et tracer les courbes | Les calculs sur listes sont indépendants du portefeuille et du format des fichiers |
| `utils.py` et `exceptions.py` | Construire les composants et signaler les erreurs | Registres, décorateurs, hiérarchie issue de `BacktestError` |
| `scenarios.py` et `__main__.py` | Décrire et lancer les simulations | Dictionnaires séparés de l’exécution |

**Séances 1 à 3.** Le projet reprend l’encapsulation, les méthodes spéciales et le polymorphisme. Le TP de backtesting faisait générer les signaux par une stratégie abstraite. Ici, les opérations qui varient ont chacune leur interface abstraite. La classe concrète `Strategy` fixe leur ordre d’application. On peut ainsi conserver le même signal en changeant uniquement la pondération ou le plafond. Les exceptions spécifiques suivent la logique de l’exercice de validation des cotations.

**Séance 4.** Le registre par décorateur et la fonction `create` adaptent `register_instrument` et `create_instrument` du corrigé du rapport de fin de journée (EOD). Les rendements simples, l’écart-type d’échantillon et le drawdown reprennent les calculs du module statistique du même corrigé. Les classes de données utilisent `@dataclass(frozen=True)`. Ce réglage empêche de réaffecter un champ. Les dictionnaires et tableaux qu’il contient restent modifiables. La copie du dictionnaire fourni protège la configuration des modifications ultérieures de l’appelant.

**Séance 5.** L’organisation `src/`, `tests/`, `pyproject.toml` et `__main__.py` reprend le projet de démonstration. Les tests utilisent notamment `pytest.approx`, `pytest.raises`, les fixtures et des réponses HTTP simulées. Ils vérifient les calculs à la main, la stabilité des décisions passées lorsque le futur change, la parité API/CSV, les erreurs, les extensions et les simulations réelles.

### Ajouter un scénario ou une classe

Un scénario supplémentaire se définit par un dictionnaire et une entrée dans `SCENARIOS`. Le regroupement des graphiques accepte également une stratégie sans référence. Pour un signal inédit, le décorateur inscrit la classe dans le registre au moment de l’import. L’exemple suivant sélectionne les trois plus fortes baisses sur 30 jours.

```python
from crypto_backtester import run_backtest
from crypto_backtester.scenarios import MOMENTUM
from crypto_backtester.strategy import SIGNALS, Signal
from crypto_backtester.utils import check_integer, register


@register(SIGNALS, "reversal")
class ReversalSignal(Signal):
    def __init__(self, lookback: int):
        check_integer("lookback", lookback, minimum=1)
        self.lookback = lookback

    def generate_signals(self, data):
        return 1 - data.prices.iloc[-1] / data.prices.iloc[-1 - self.lookback]


reversal = {
    **MOMENTUM,
    "strategy": {
        "filters": [{"signal": {"name": "reversal", "lookback": 30}, "top_n": 3}],
        "weighting": {"name": "equal"},
    },
}
print(run_backtest(reversal))
```

Pour rendre ce signal disponible à chaque lancement, placer la classe dans `strategy/signals.py`. Une autre pondération hérite de `Weighting` et définit `compute_weights(data)` avec `@register(WEIGHTINGS, "nom")`. Une nouvelle contrainte hérite de `Constraint` et définit `apply(weights)` avec `@register(CONSTRAINTS, "nom")`. Chaque composant qui lit des capitalisations déclare `needs_market_cap = True`. Les signaux et pondérations utilisant des cours passés indiquent leur `lookback`. Aucun de ces ajouts ne demande de modifier le moteur.

### Exemple facultatif de combinaison à 50/50

Dans `DEFI_MOMENTUM`, deux filtres se succèdent. Ici, deux stratégies décident séparément sur le même univers à chaque rebalancement mensuel. Chacune apporte la moitié de ses poids cibles. Un actif sélectionné parmi les cinq par les deux stratégies reçoit 20 %, contre 10 % si une seule le retient. Le portefeuille paie les frais sur les transactions nettes après combinaison. Cet exemple indépendant ne change pas les dix simulations de référence.

```python
from crypto_backtester import run_backtest
from crypto_backtester.scenarios import MOMENTUM, MOVING_AVERAGE
from crypto_backtester.strategy import WEIGHTINGS, Strategy, Weighting
from crypto_backtester.utils import register


@register(WEIGHTINGS, "half_and_half")
class HalfAndHalf(Weighting):
    def __init__(self, first, second):
        self.first = Strategy.from_config(first)
        self.second = Strategy.from_config(second)
        self.lookback = max(self.first.lookback, self.second.lookback)
        self.needs_market_cap = self.first.needs_market_cap or self.second.needs_market_cap

    def compute_weights(self, data):
        a = self.first.compute_weights(data)
        b = self.second.compute_weights(data)
        return a.add(b, fill_value=0) / 2


mix = {"name": "half_and_half", "first": MOMENTUM["strategy"], "second": MOVING_AVERAGE["strategy"]}
params = {**MOMENTUM, "strategy": {"filters": [], "weighting": mix}}
result = run_backtest(params)
print(result.target_weights.iloc[0].loc[lambda row: row > 0])
```

## Limites d’interprétation

- Le mode historique évite de choisir les membres d’un thème à partir d’une liste future. Sa fiabilité dépend des archives. Avec un seul relevé tardif, on ne peut pas retrouver les anciens membres sortis ou radiés. Les résultats des quatre exemples thématiques sont donc conditionnels à la composition observée fin 2026.
- Les listes explicites de candidats restent fixes. Une nouvelle grande capitalisation hors liste ne peut pas entrer dans l’indice de marché. L’admissibilité dépend aussi des dates de cotation sous le symbole conservé.
- Le modèle assimile l’USDT au dollar. Il ignore le spread, le glissement de prix, les contraintes de taille et les différences de liquidité. Le taux de frais est une hypothèse uniforme.
- L’investissement reste à 100 % même si tous les signaux sont défavorables. Les périodes étudiées sont courtes. Ces résultats ne suffisent pas à établir la supériorité durable d’une stratégie.
