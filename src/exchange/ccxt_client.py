"""CCXT exchange client wrapper with safety checks and retry logic."""

import ccxt
from typing import Dict, List, Optional, Any
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from src.config import get_exchange_config, is_live_allowed, MODE
from src.utils.logger import get_logger

logger = get_logger(__name__)


class CCXTClient:
    """
    Production-ready wrapper for CCXT exchange client.
    
    Provides normalized interface with retry logic, safety checks,
    and testnet/sandbox support.
    """
    
    def __init__(self, exchange_name: Optional[str] = None):
        """
        Initialize CCXT client.
        
        Args:
            exchange_name: Exchange name (e.g., 'binance'). Uses config default if None.
        """
        self.exchange_name = exchange_name or get_exchange_config()["name"]
        self.config = get_exchange_config()
        self.exchange: Optional[ccxt.Exchange] = None
        self._connected = False
        
    def _get_exchange_class(self):
        """Get CCXT exchange class by name."""
        exchange_class = getattr(ccxt, self.exchange_name)
        return exchange_class
    
    def connect(self) -> None:
        """
        Initialize and connect to exchange.
        
        For websocket support, this sets up the connection.
        For REST-only exchanges, this just initializes the client.
        """
        if self._connected:
            return
        
        try:
            exchange_class = self._get_exchange_class()
            config = self.config.copy()
            
            # Enable testnet if configured
            if self.testnet_mode():
                if hasattr(exchange_class, 'options') and exchange_class.options and "testnet" in exchange_class.options:
                    config["options"]["testnet"] = True
                logger.info(f"Connecting to {self.exchange_name} testnet")
            else:
                logger.info(f"Connecting to {self.exchange_name} (live mode)")
            
            self.exchange = exchange_class(config)
            self._connected = True
            logger.info(f"Connected to {self.exchange_name}")
            
        except Exception as e:
            logger.error(f"Failed to connect to {self.exchange_name}: {e}")
            raise
    
    def testnet_mode(self) -> bool:
        """
        Check if client is in testnet/sandbox mode.
        
        Returns:
            True if in testnet/sandbox mode, False if live.
        """
        return MODE in ["sandbox", "testnet"] or self.config.get("testnet", True)
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.ExchangeNotAvailable))
    )
    def fetch_orderbook(self, symbol: str, depth: int = 50) -> Dict[str, Any]:
        """
        Fetch normalized orderbook.
        
        Args:
            symbol: Trading pair (e.g., 'BTC/USDT')
            depth: Number of levels to fetch
        
        Returns:
            Normalized dict with 'bids' and 'asks' lists of [price, size].
        """
        if not self._connected:
            self.connect()
        
        try:
            orderbook = self.exchange.fetch_order_book(symbol, depth)
            
            # Normalize structure
            return {
                "bids": [[float(bid[0]), float(bid[1])] for bid in orderbook.get("bids", [])],
                "asks": [[float(ask[0]), float(ask[1])] for ask in orderbook.get("asks", [])],
                "timestamp": orderbook.get("timestamp"),
            }
        except Exception as e:
            logger.error(f"Error fetching orderbook for {symbol}: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.ExchangeNotAvailable))
    )
    def fetch_trades(self, symbol: str, since: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Fetch recent trades.
        
        Args:
            symbol: Trading pair
            since: Timestamp in milliseconds (optional)
            limit: Maximum number of trades to fetch
        
        Returns:
            List of trade dicts with 'price', 'amount', 'side', 'timestamp'.
        """
        if not self._connected:
            self.connect()
        
        try:
            trades = self.exchange.fetch_trades(symbol, since=since, limit=limit)
            
            # Normalize structure
            normalized = []
            for trade in trades:
                normalized.append({
                    "price": float(trade["price"]),
                    "amount": float(trade["amount"]),
                    "side": trade["side"],  # 'buy' or 'sell'
                    "timestamp": trade["timestamp"],
                    "id": trade.get("id"),
                })
            
            return normalized
        except Exception as e:
            logger.error(f"Error fetching trades for {symbol}: {e}")
            raise
    
    def create_limit_order(
        self,
        symbol: str,
        side: str,
        price: float,
        amount: float,
        params: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create a limit order with safety checks.
        
        Args:
            symbol: Trading pair
            side: 'buy' or 'sell'
            price: Limit price
            amount: Order size
            params: Additional exchange-specific parameters
        
        Returns:
            Order response dict with 'id', 'status', etc.
        
        Raises:
            RuntimeError: If live trading is not allowed and mode is 'live'.
        """
        # Safety check: prevent live orders unless explicitly allowed
        if MODE == "live" and not is_live_allowed():
            error_msg = (
                "LIVE TRADING BLOCKED: MMX_ALLOW_LIVE environment variable "
                "must be set to 'true' to place live orders. "
                f"Current mode: {MODE}, MMX_ALLOW_LIVE: {is_live_allowed()}"
            )
            logger.critical(error_msg)
            raise RuntimeError(error_msg)
        
        if not self._connected:
            self.connect()
        
        try:
            logger.info(f"Creating {side} limit order: {symbol} @ {price} x {amount}")
            order = self.exchange.create_limit_order(
                symbol=symbol,
                side=side,
                amount=amount,
                price=price,
                params=params or {}
            )
            logger.info(f"Order created: {order.get('id')} - {order.get('status')}")
            return order
        except Exception as e:
            logger.error(f"Error creating order: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.ExchangeNotAvailable))
    )
    def cancel_order(self, order_id: str, symbol: str) -> Dict[str, Any]:
        """
        Cancel an order.
        
        Args:
            order_id: Order ID to cancel
            symbol: Trading pair
        
        Returns:
            Cancellation response dict.
        """
        if not self._connected:
            self.connect()
        
        try:
            logger.info(f"Cancelling order {order_id} for {symbol}")
            result = self.exchange.cancel_order(order_id, symbol)
            logger.info(f"Order {order_id} cancelled: {result.get('status')}")
            return result
        except Exception as e:
            logger.error(f"Error cancelling order {order_id}: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ccxt.NetworkError, ccxt.ExchangeNotAvailable))
    )
    def fetch_balance(self) -> Dict[str, Any]:
        """
        Fetch account balance.
        
        Returns:
            Balance dict with free/total/used amounts per currency.
        """
        if not self._connected:
            self.connect()
        
        try:
            balance = self.exchange.fetch_balance()
            return balance
        except Exception as e:
            logger.error(f"Error fetching balance: {e}")
            raise
    
    def fetch_open_orders(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Fetch open orders.
        
        Args:
            symbol: Optional trading pair filter
        
        Returns:
            List of open order dicts.
        """
        if not self._connected:
            self.connect()
        
        try:
            orders = self.exchange.fetch_open_orders(symbol)
            return orders
        except Exception as e:
            logger.error(f"Error fetching open orders: {e}")
            raise

