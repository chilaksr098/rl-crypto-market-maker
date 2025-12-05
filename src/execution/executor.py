"""Order execution engine with safety checks and kill switch."""

import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from src.exchange.ccxt_client import CCXTClient
from src.config import MODE, is_live_allowed
from src.utils.logger import get_logger

logger = get_logger(__name__)


class Executor:
    """
    Order execution engine with quote management and safety controls.
    
    Handles atomic quote replacement, order tracking, and emergency kill switch.
    """
    
    def __init__(self, ccxt_client: CCXTClient, mode: str = "sandbox"):
        """
        Initialize executor.
        
        Args:
            ccxt_client: CCXT client instance
            mode: Execution mode ('sandbox', 'testnet', 'live')
        """
        self.client = ccxt_client
        self.mode = mode
        self.open_orders: Dict[str, Dict] = {}  # order_id -> order_info
        self.kill_switch_active = False
        self.kill_switch_flag_path = Path("logs/kill_switch.flag")
        
        # Check kill switch on init
        if self.kill_switch_flag_path.exists():
            logger.warning("Kill switch flag file exists - trading is disabled")
            self.kill_switch_active = True
    
    def create_quote(
        self,
        symbol: str,
        bid_price: float,
        bid_size: float,
        ask_price: float,
        ask_size: float,
    ) -> Dict[str, Any]:
        """
        Atomically replace previous quotes with new ones.
        
        Cancels existing orders and places new bid/ask quotes.
        
        Args:
            symbol: Trading pair
            bid_price: Bid limit price
            bid_size: Bid size
            ask_price: Ask limit price
            ask_size: Ask size
        
        Returns:
            Dict with order IDs and statuses
        
        Raises:
            RuntimeError: If kill switch is active or live trading not allowed
        """
        # Check kill switch
        if self._check_kill_switch():
            raise RuntimeError("Kill switch is active - cannot place orders")
        
        # Safety check for live mode
        if self.mode == "live" and not is_live_allowed():
            error_msg = (
                "LIVE TRADING BLOCKED: Cannot place orders in live mode "
                "without MMX_ALLOW_LIVE=true"
            )
            logger.critical(error_msg)
            raise RuntimeError(error_msg)
        
        result = {
            "bid_order": None,
            "ask_order": None,
            "status": "pending",
        }
        
        try:
            # Cancel existing orders for this symbol
            self._cancel_symbol_orders(symbol)
            
            # Place new bid order
            if bid_size > 0 and bid_price > 0:
                try:
                    bid_order = self.client.create_limit_order(
                        symbol=symbol,
                        side="buy",
                        price=bid_price,
                        amount=bid_size,
                    )
                    result["bid_order"] = bid_order
                    if bid_order.get("id"):
                        self.open_orders[bid_order["id"]] = {
                            "symbol": symbol,
                            "side": "buy",
                            "price": bid_price,
                            "size": bid_size,
                            "timestamp": time.time(),
                        }
                    logger.info(f"Placed bid: {bid_price} x {bid_size}")
                except Exception as e:
                    logger.error(f"Error placing bid order: {e}")
                    result["bid_order"] = {"error": str(e)}
            
            # Place new ask order
            if ask_size > 0 and ask_price > 0:
                try:
                    ask_order = self.client.create_limit_order(
                        symbol=symbol,
                        side="sell",
                        price=ask_price,
                        amount=ask_size,
                    )
                    result["ask_order"] = ask_order
                    if ask_order.get("id"):
                        self.open_orders[ask_order["id"]] = {
                            "symbol": symbol,
                            "side": "sell",
                            "price": ask_price,
                            "size": ask_size,
                            "timestamp": time.time(),
                        }
                    logger.info(f"Placed ask: {ask_price} x {ask_size}")
                except Exception as e:
                    logger.error(f"Error placing ask order: {e}")
                    result["ask_order"] = {"error": str(e)}
            
            result["status"] = "completed"
            
        except Exception as e:
            logger.error(f"Error in create_quote: {e}")
            result["status"] = "error"
            result["error"] = str(e)
        
        return result
    
    def cancel_all(self, symbol: Optional[str] = None) -> None:
        """
        Cancel all open orders, optionally filtered by symbol.
        
        Args:
            symbol: Optional symbol filter
        """
        try:
            if symbol:
                self._cancel_symbol_orders(symbol)
            else:
                # Cancel all orders
                for order_id, order_info in list(self.open_orders.items()):
                    try:
                        self.client.cancel_order(order_id, order_info["symbol"])
                        del self.open_orders[order_id]
                    except Exception as e:
                        logger.error(f"Error cancelling order {order_id}: {e}")
            
            logger.info(f"Cancelled all orders{' for ' + symbol if symbol else ''}")
        except Exception as e:
            logger.error(f"Error in cancel_all: {e}")
    
    def _cancel_symbol_orders(self, symbol: str) -> None:
        """Cancel all orders for a specific symbol."""
        orders_to_cancel = [
            (oid, info) for oid, info in self.open_orders.items()
            if info["symbol"] == symbol
        ]
        
        for order_id, order_info in orders_to_cancel:
            try:
                self.client.cancel_order(order_id, symbol)
                del self.open_orders[order_id]
            except Exception as e:
                logger.warning(f"Error cancelling order {order_id}: {e}")
    
    def emergency_kill_switch(self) -> None:
        """
        Activate emergency kill switch.
        
        Cancels all orders, stops trading loop, and writes persistent flag file.
        """
        logger.critical("EMERGENCY KILL SWITCH ACTIVATED")
        
        # Cancel all orders
        try:
            self.cancel_all()
        except Exception as e:
            logger.error(f"Error cancelling orders during kill switch: {e}")
        
        # Set flag
        self.kill_switch_active = True
        
        # Write persistent flag file
        self.kill_switch_flag_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.kill_switch_flag_path, "w") as f:
            json.dump({
                "active": True,
                "timestamp": time.time(),
                "mode": self.mode,
            }, f, indent=2)
        
        logger.critical(f"Kill switch flag written to {self.kill_switch_flag_path}")
        logger.critical("Trading is now disabled. Remove flag file to re-enable.")
    
    def _check_kill_switch(self) -> bool:
        """
        Check if kill switch is active.
        
        Returns:
            True if kill switch is active
        """
        # Check in-memory flag
        if self.kill_switch_active:
            return True
        
        # Check persistent flag file
        if self.kill_switch_flag_path.exists():
            try:
                with open(self.kill_switch_flag_path, "r") as f:
                    flag_data = json.load(f)
                    if flag_data.get("active", False):
                        self.kill_switch_active = True
                        return True
            except Exception as e:
                logger.warning(f"Error reading kill switch flag: {e}")
        
        return False
    
    def get_open_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """
        Get list of open orders.
        
        Args:
            symbol: Optional symbol filter
        
        Returns:
            List of order dicts
        """
        if symbol:
            return [
                {"id": oid, **info}
                for oid, info in self.open_orders.items()
                if info["symbol"] == symbol
            ]
        return [{"id": oid, **info} for oid, info in self.open_orders.items()]
    
    def persist_orders(self, filepath: Optional[str] = None) -> None:
        """
        Persist open orders to file for recovery.
        
        Args:
            filepath: Optional custom filepath
        """
        if filepath is None:
            filepath = "logs/open_orders.json"
        
        filepath_obj = Path(filepath)
        filepath_obj.parent.mkdir(parents=True, exist_ok=True)
        
        with open(filepath_obj, "w") as f:
            json.dump(self.open_orders, f, indent=2, default=str)
        
        logger.info(f"Persisted {len(self.open_orders)} orders to {filepath}")

