"""Configuration management with environment variable support."""

import os
from typing import Dict, Any
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Default configuration values
DEFAULT_SYMBOL = "BTC/USDT"
MODE = os.getenv("MODE", "sandbox")  # sandbox/testnet/live
LOB_LEVELS = 10
INVENTORY_LIMIT = 10.0  # units
MAX_HEDGE_PER_MIN = 5.0
TOXICITY_THRESHOLD = 0.65
MAX_QUOTE_SIZE = 1.0  # units

# Exchange configuration
EXCHANGE_TESTNET_URLS: Dict[str, str] = {
    "binance": "https://testnet.binance.vision",
    "binanceus": "https://testnet.binance.vision",
    "kraken": "",  # Kraken doesn't have separate testnet URL
}

# Fee schedules (maker/taker in basis points)
FEE_SCHEDULE: Dict[str, Dict[str, float]] = {
    "binance": {"maker": 2.0, "taker": 4.0},  # 0.02% maker, 0.04% taker
    "kraken": {"maker": 1.6, "taker": 2.6},  # 0.016% maker, 0.026% taker
    "default": {"maker": 2.0, "taker": 4.0},
}

# RL reward parameters
LAMBDA_INV = 0.01  # Inventory penalty coefficient
LAMBDA_TOX = 0.1  # Toxicity penalty coefficient

# Risk management
MAX_DAILY_DRAWDOWN_PCT = 5.0  # Circuit breaker threshold (%)
CIRCUIT_BREAKER_COOLDOWN_SEC = 3600  # 1 hour

# Environment variables
EXCHANGE_API_KEY = os.getenv("EXCHANGE_API_KEY", "")
EXCHANGE_SECRET = os.getenv("EXCHANGE_SECRET", "")
EXCHANGE_TESTNET = os.getenv("EXCHANGE_TESTNET", "true").lower() == "true"
EXCHANGE_NAME = os.getenv("EXCHANGE_NAME", "binance")
MMX_ALLOW_LIVE = os.getenv("MMX_ALLOW_LIVE", "false").lower() == "true"


def load_config() -> Dict[str, Any]:
    """
    Load and return complete configuration dictionary.
    
    Returns:
        Dictionary containing all configuration parameters.
    """
    return {
        "symbol": DEFAULT_SYMBOL,
        "mode": MODE,
        "lob_levels": LOB_LEVELS,
        "inventory_limit": INVENTORY_LIMIT,
        "max_hedge_per_min": MAX_HEDGE_PER_MIN,
        "toxicity_threshold": TOXICITY_THRESHOLD,
        "max_quote_size": MAX_QUOTE_SIZE,
        "exchange": {
            "name": EXCHANGE_NAME,
            "api_key": EXCHANGE_API_KEY,
            "secret": EXCHANGE_SECRET,
            "testnet": EXCHANGE_TESTNET,
            "testnet_url": EXCHANGE_TESTNET_URLS.get(EXCHANGE_NAME, ""),
        },
        "fees": FEE_SCHEDULE.get(EXCHANGE_NAME, FEE_SCHEDULE["default"]),
        "rl": {
            "lambda_inv": LAMBDA_INV,
            "lambda_tox": LAMBDA_TOX,
        },
        "risk": {
            "max_daily_drawdown_pct": MAX_DAILY_DRAWDOWN_PCT,
            "circuit_breaker_cooldown_sec": CIRCUIT_BREAKER_COOLDOWN_SEC,
        },
    }


def is_live_allowed() -> bool:
    """
    Check if live trading is explicitly allowed.
    
    Returns:
        True if MMX_ALLOW_LIVE environment variable is set to 'true' and MODE is 'live'.
    """
    return MMX_ALLOW_LIVE and MODE == "live"


def get_exchange_config() -> Dict[str, Any]:
    """
    Get exchange-specific configuration.
    
    Returns:
        Dictionary with exchange settings.
    """
    return {
        "name": EXCHANGE_NAME,
        "apiKey": EXCHANGE_API_KEY,
        "secret": EXCHANGE_SECRET,
        "enableRateLimit": True,
        "options": {
            "defaultType": "spot",
        },
    }

