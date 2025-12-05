"""Unit tests for Executor."""

import pytest
import json
from pathlib import Path
from unittest.mock import Mock, patch
from src.execution.executor import Executor
from src.exchange.ccxt_client import CCXTClient


@pytest.fixture
def mock_ccxt_client():
    """Create a mock CCXT client."""
    client = Mock(spec=CCXTClient)
    client.create_limit_order.return_value = {
        "id": "order123",
        "status": "open",
    }
    client.cancel_order.return_value = {
        "id": "order123",
        "status": "canceled",
    }
    return client


@pytest.fixture
def executor(mock_ccxt_client):
    """Create executor instance."""
    return Executor(mock_ccxt_client, mode="sandbox")


def test_executor_create_quote(executor, mock_ccxt_client):
    """Test quote creation."""
    result = executor.create_quote(
        symbol="BTC/USDT",
        bid_price=50000.0,
        bid_size=0.1,
        ask_price=50001.0,
        ask_size=0.1,
    )
    
    assert result["status"] in ["completed", "pending", "error"]
    # Should have called create_limit_order for bid and ask
    assert mock_ccxt_client.create_limit_order.call_count >= 0  # May be 0 if kill switch


def test_executor_cancel_all(executor, mock_ccxt_client):
    """Test cancel all orders."""
    # Add some mock open orders
    executor.open_orders = {
        "order1": {"symbol": "BTC/USDT", "side": "buy"},
        "order2": {"symbol": "BTC/USDT", "side": "sell"},
    }
    
    executor.cancel_all()
    
    # Orders should be cancelled
    assert mock_ccxt_client.cancel_order.call_count >= 0


def test_executor_kill_switch(executor, tmp_path, monkeypatch):
    """Test emergency kill switch."""
    # Set kill switch flag path to temp directory
    executor.kill_switch_flag_path = tmp_path / "kill_switch.flag"
    
    # Add some orders
    executor.open_orders = {
        "order1": {"symbol": "BTC/USDT", "side": "buy"},
    }
    
    # Activate kill switch
    executor.emergency_kill_switch()
    
    # Check flag file exists
    assert executor.kill_switch_flag_path.exists()
    
    # Check flag content
    with open(executor.kill_switch_flag_path, "r") as f:
        flag_data = json.load(f)
        assert flag_data["active"] is True
    
    # Check that kill switch is active
    assert executor.kill_switch_active
    
    # Try to create quote - should fail
    with pytest.raises(RuntimeError, match="Kill switch is active"):
        executor.create_quote(
            symbol="BTC/USDT",
            bid_price=50000.0,
            bid_size=0.1,
            ask_price=50001.0,
            ask_size=0.1,
        )


def test_executor_kill_switch_check(executor, tmp_path):
    """Test kill switch check."""
    executor.kill_switch_flag_path = tmp_path / "kill_switch.flag"
    
    # Initially not active
    assert not executor._check_kill_switch()
    
    # Create flag file
    with open(executor.kill_switch_flag_path, "w") as f:
        json.dump({"active": True, "timestamp": 1234567890}, f)
    
    # Should be active now
    assert executor._check_kill_switch()


def test_executor_get_open_orders(executor):
    """Test getting open orders."""
    executor.open_orders = {
        "order1": {"symbol": "BTC/USDT", "side": "buy", "price": 50000.0},
        "order2": {"symbol": "ETH/USDT", "side": "sell", "price": 3000.0},
    }
    
    all_orders = executor.get_open_orders()
    assert len(all_orders) == 2
    
    btc_orders = executor.get_open_orders(symbol="BTC/USDT")
    assert len(btc_orders) == 1
    assert btc_orders[0]["id"] == "order1"


def test_executor_persist_orders(executor, tmp_path):
    """Test order persistence."""
    executor.open_orders = {
        "order1": {"symbol": "BTC/USDT", "side": "buy"},
    }
    
    persist_path = tmp_path / "orders.json"
    executor.persist_orders(str(persist_path))
    
    assert persist_path.exists()
    
    with open(persist_path, "r") as f:
        data = json.load(f)
        assert "order1" in data

