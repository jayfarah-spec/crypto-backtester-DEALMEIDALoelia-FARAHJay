"""Chaque scénario est défini par un dictionnaire de paramètres."""

DATA = {"name": "csv", "folder": "data"}
FEE_RATE = 0.001  # Les frais s’appliquent aux achats et aux ventes.

# Ces identifiants figurent dans data/theme_list.csv.
LAYER_1 = "layer-1"
AI = "artificial-intelligence"
DEFI = "decentralized-finance-defi"

# Le même groupe de candidats sert à comparer les stratégies depuis 2024.
# On utilise uniquement les prix sur cette période.
LARGE_COINS_2024 = ["BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "AVAX", "DOGE", "DOT", "POL", "TRX", "LINK", "GRAM",
                    "SHIB", "ICP", "LTC", "BCH", "UNI", "ATOM", "NEAR", "XLM", "FIL", "OP", "INJ"]
# Les 24 candidats sont classés selon leur capitalisation du 31 décembre 2025.
# Le classement est recalculé avant chaque rééquilibrage.
LARGE_COINS_2026 = ["BTC", "ETH", "BNB", "XRP", "SOL", "TRX", "DOGE", "ADA", "BCH", "LINK", "ZEC", "XLM",
                    "HYPE", "LTC", "AVAX", "SUI", "HBAR", "SHIB", "GRAM", "WLFI", "UNI", "DOT", "TAO", "AAVE"]
# On conserve les cours disponibles sous les symboles POL et GRAM.

STAKED = ["BNSOL"]  # On évite une exposition supplémentaire à SOL.

# Indice de marché.
MARKET_INDEX = {
    "start_date": "2026-01-01",  # Les capitalisations sont disponibles dès la veille.
    "end_date": "2026-12-27",
    "universe": {"tickers": LARGE_COINS_2026},
    "strategy": {
        "filters": [{"signal": {"name": "market_cap"}, "top_n": 10}],
        "weighting": {"name": "market_cap"},
        "constraints": [{"name": "max_weight", "max_weight": 0.30}],
    },
    "rebalancing": "monthly",
    "fee_rate": FEE_RATE,
    "data": DATA,
}

# Les compositions fournies ont été observées après la période étudiée.
# Le mode rétrospectif est donc explicite dans les exemples.
# Indice thématique pondéré par les capitalisations.
AI_INDEX = {
    **MARKET_INDEX,
    "universe": {"theme": AI, "membership": "snapshot"},
    "missing_market_cap": "exclude",  # Chaque exclusion est datée et justifiée.
}

# Indice thématique à poids égaux.
DEFI_EQUAL_INDEX = {
    **MARKET_INDEX,
    "universe": {"theme": DEFI, "membership": "snapshot", "exclude": STAKED},
    "missing_market_cap": "exclude",
    "strategy": {
        "filters": [{"signal": {"name": "market_cap"}, "top_n": 10}],
        "weighting": {"name": "equal"},
    },
}

# Stratégie quantitative fondée sur les prix.
MOMENTUM = {
    "start_date": "2024-01-01",
    "end_date": "2026-12-27",
    "universe": {"tickers": LARGE_COINS_2024},
    "strategy": {
        "filters": [{"signal": {"name": "momentum", "lookback": 90}, "top_n": 5}],
        "weighting": {"name": "equal"},
    },
    "rebalancing": "monthly",
    "fee_rate": FEE_RATE,
    "data": DATA,
}

MOVING_AVERAGE = {
    **MOMENTUM,
    "strategy": {
        "filters": [{"signal": {"name": "moving_average", "short_window": 20, "long_window": 90}, "top_n": 5}],
        "weighting": {"name": "equal"},
    },
}

# On privilégie les actifs les moins volatils du thème et on limite leur poids.
LAYER_1_LOW_VOLATILITY = {
    **MOMENTUM,
    "universe": {"theme": LAYER_1, "membership": "snapshot"},
    "strategy": {
        "filters": [{"signal": {"name": "low_volatility", "lookback": 60}, "top_n": 8}],
        "weighting": {"name": "inverse_volatility", "lookback": 60},
        "constraints": [{"name": "max_weight", "max_weight": 0.25}],
    },
}

# On classe les 20 plus grandes capitalisations de la DeFi selon leur momentum.
DEFI_MOMENTUM = {
    **DEFI_EQUAL_INDEX,
    "strategy": {
        "filters": [
            {"signal": {"name": "market_cap"}, "top_n": 20},
            {"signal": {"name": "momentum", "lookback": 90}, "top_n": 5},
        ],
        "weighting": {"name": "equal"},
    },
}

# Les références répartissent le capital également entre les actifs admissibles.
EQUAL_WEIGHT_2024 = {**MOMENTUM, "strategy": {"filters": [], "weighting": {"name": "equal"}}}
BITCOIN_2024 = {**EQUAL_WEIGHT_2024, "universe": {"tickers": ["BTC"]}}
BITCOIN_2026 = {**BITCOIN_2024, "start_date": MARKET_INDEX["start_date"]}

SCENARIOS = {
    # Simulations depuis 2024.
    "bitcoin_2024": BITCOIN_2024,
    "equal_weight_2024": EQUAL_WEIGHT_2024,
    "momentum": MOMENTUM,
    "moving_average": MOVING_AVERAGE,
    "layer_1_low_volatility": LAYER_1_LOW_VOLATILITY,
    # Simulations de 2026.
    "bitcoin_2026": BITCOIN_2026,
    "market_index": MARKET_INDEX,
    "ai_index": AI_INDEX,
    "defi_equal_index": DEFI_EQUAL_INDEX,
    "defi_momentum": DEFI_MOMENTUM,
}

BENCHMARKS = ["bitcoin_2024", "equal_weight_2024", "bitcoin_2026"]
