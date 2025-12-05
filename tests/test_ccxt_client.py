"""Unit tests for CCXT client wrapper."""

import pytest
from unittest.mock import Mock, patch, MagicMock
from src.exchange.ccxt_client import CCXTClient
from src.config import MODE, MMX_ALLOW_LIVE
import os


@pytest.fixture
def mock_ccxt_exchange():
    """Create a mock CCXT exchange."""
    exchange = Mock()
    exchange.fetch_order_book.return_value = {
        "bids": [[50000.0, 1.0], [49999.0, 2.0]],
        "asks": [[50001.0, 1.0], [50002.0, 2.0]],
        "timestamp": 1234567890000,
    }
    exchange.fetch_trades.return_value = [
        {
            "price": 50000.0,
            "amount": 0.1,
            "side": "buy",
            "timestamp": 1234567890000,
            "id": "trade1",
        }
    ]
    exchange.create_limit_order.return_value = {
        "id": "order123",
        "status": "open",
        "symbol": "BTC/USDT",
        "side": "buy",
        "price": 50000.0,
        "amount": 1.0,
    }
    exchange.cancel_order.return_value = {"id": "order123", "status": "canceled"}
    exchange.fetch_balance.return_value = {"USDT": {"free": 10000.0, "total": 10000.0}}
    exchange.fetch_open_orders.return_value = []
    return exchange


@pytest.fixture
def ccxt_client(mock_ccxt_exchange):
    """Create CCXT client with mocked exchange."""
    with patch("src.exchange.ccxt_client.ccxt") as mock_ccxt:
        mock_ccxt.binance = Mock(return_value=mock_ccxt_exchange)
        mock_ccxt_exchange.options = {}
        
        client = CCXTClient(exchange_name="binance")
        client.exchange = mock_ccxt_exchange
        client._connected = True
        return client


def test_ccxt_client_connect(ccxt_client):
    """Test client connection."""
    ccxt_client._connected = False
    ccxt_client.connect()
    assert ccxt_client._connected


def test_fetch_orderbook(ccxt_client):
    """Test orderbook fetching."""
    orderbook = ccxt_client.fetch_orderbook("BTC/USDT", depth=10)
    
    assert "bids" in orderbook
    assert "asks" in orderbook
    assert len(orderbook["bids"]) == 2
    assert orderbook["bids"][0] == [50000.0, 1.0]


def test_fetch_trades(ccxt_client):
    """Test trade fetching."""
    trades = ccxt_client.fetch_trades("BTC/USDT", limit=10)
    
    assert len(trades) == 1
    assert trades[0]["price"] == 50000.0
    assert trades[0]["side"] == "buy"


def test_create_limit_order_sandbox(ccxt_client, monkeypatch):
    """Test order creation in sandbox mode."""
    monkeypatch.setenv("MODE", "sandbox")
    monkeypatch.setenv("MMX_ALLOW_LIVE", "false")
    
    # Reload config
    import importlib
    import src.config
    importlib.reload(src.config)
    
    order = ccxt_client.create_limit_order(
        symbol="BTC/USDT",
        side="buy",
        price=50000.0,
        amount=1.0,
    )
    
    assert order["id"] == "order123"
    ccxt_client.exchange.create_limit_order.assert_called_once()


def test_create_limit_order_live_blocked(ccxt_client, monkeypatch):
    """Test that live orders are blocked without MMX_ALLOW_LIVE."""
    monkeypatch.setenv("MODE", "live")
    monkeypatch.setenv("MMX_ALLOW_LIVE", "false")
    
    # Reload config
    import importlib
    import src.config
    importlib.reload(src.config)
    
    with pytest.raises(RuntimeError, match="LIVE TRADING BLOCKED"):
        ccxt_client.create_limit_order(
            symbol="BTC/USDT",
            side="buy",
            price=50000.0,
            amount=1.0,
        )


def test_cancel_order(ccxt_client):
    """Test order cancellation."""
    result = ccxt_client.cancel_order("order123", "BTC/USDT")
    
    assert result["status"] == "canceled"
    ccxt_client.exchange.cancel_order.assert_called_once_with("order123", "BTC/USDT")


def test_fetch_balance(ccxt_client):
    """Test balance fetching."""
    balance = ccxt_client.fetch_balance()
    
    assert "USDT" in balance
    assert balance["USDT"]["free"] == 10000.0


def test_testnet_mode(ccxt_client, monkeypatch):
    """Test testnet mode detection."""
    monkeypatch.setenv("MODE", "testnet")
    
    import importlib
    import src.config
    importlib.reload(src.config)
    
    assert ccxt_client.testnet_mode()

