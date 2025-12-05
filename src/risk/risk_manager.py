"""Risk management with inventory limits, toxicity gating, and circuit breakers."""

import time
from typing import Tuple, Optional
from datetime import datetime, timedelta
from src.config import (
    INVENTORY_LIMIT, TOXICITY_THRESHOLD, MAX_DAILY_DRAWDOWN_PCT,
    CIRCUIT_BREAKER_COOLDOWN_SEC, MAX_QUOTE_SIZE
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RiskManager:
    """
    Risk management system with multiple safety checks.
    
    Enforces inventory limits, toxicity gating, notional limits, and circuit breakers.
    """
    
    def __init__(
        self,
        inventory_limit: float = INVENTORY_LIMIT,
        toxicity_threshold: float = TOXICITY_THRESHOLD,
        max_daily_drawdown_pct: float = MAX_DAILY_DRAWDOWN_PCT,
        circuit_breaker_cooldown_sec: int = CIRCUIT_BREAKER_COOLDOWN_SEC,
        max_quote_size: float = MAX_QUOTE_SIZE,
    ):
        """
        Initialize risk manager.
        
        Args:
            inventory_limit: Maximum allowed inventory (absolute value)
            toxicity_threshold: Maximum allowed toxicity score for quotes
            max_daily_drawdown_pct: Circuit breaker threshold (%)
            circuit_breaker_cooldown_sec: Cooldown period after circuit breaker
            max_quote_size: Maximum size per quote
        """
        self.inventory_limit = inventory_limit
        self.toxicity_threshold = toxicity_threshold
        self.max_daily_drawdown_pct = max_daily_drawdown_pct
        self.circuit_breaker_cooldown_sec = circuit_breaker_cooldown_sec
        self.max_quote_size = max_quote_size
        
        # Circuit breaker state
        self.paused_until: Optional[float] = None
        self.daily_start_pnl: Optional[float] = None
        self.daily_start_time: Optional[datetime] = None
        self.max_daily_pnl: Optional[float] = None
    
    def approve_quote(
        self,
        bid: float,
        ask: float,
        size_bid: float,
        size_ask: float,
        inventory: float,
        toxicity: float,
        current_pnl: float = 0.0,
    ) -> Tuple[bool, str]:
        """
        Approve or reject a quote based on risk checks.
        
        Args:
            bid: Proposed bid price
            ask: Proposed ask price
            size_bid: Proposed bid size
            size_ask: Proposed ask size
            inventory: Current inventory
            toxicity: Current toxicity score
            current_pnl: Current PnL for drawdown calculation
        
        Returns:
            Tuple of (approved: bool, reason: str)
        """
        # Check circuit breaker
        if self._is_circuit_breaker_active():
            return False, "circuit_breaker_active"
        
        # Check inventory limit
        if abs(inventory) > self.inventory_limit:
            return False, f"inventory_limit_exceeded: {inventory} > {self.inventory_limit}"
        
        # Check toxicity threshold
        if toxicity > self.toxicity_threshold:
            return False, f"toxicity_threshold_exceeded: {toxicity:.4f} > {self.toxicity_threshold}"
        
        # Check quote size limits
        if size_bid > self.max_quote_size:
            return False, f"bid_size_exceeded: {size_bid} > {self.max_quote_size}"
        if size_ask > self.max_quote_size:
            return False, f"ask_size_exceeded: {size_ask} > {self.max_quote_size}"
        
        # Check spread sanity (ask > bid)
        if ask <= bid:
            return False, "invalid_spread: ask <= bid"
        
        # Check notional limit (simplified: per-symbol)
        notional_bid = bid * size_bid
        notional_ask = ask * size_ask
        max_notional = 100000.0  # $100k default limit
        if notional_bid > max_notional or notional_ask > max_notional:
            return False, f"notional_limit_exceeded: {max(notional_bid, notional_ask)} > {max_notional}"
        
        # Check daily drawdown
        if self._check_daily_drawdown(current_pnl):
            self._trigger_circuit_breaker()
            return False, "daily_drawdown_limit_exceeded"
        
        return True, "approved"
    
    def _is_circuit_breaker_active(self) -> bool:
        """Check if circuit breaker is currently active."""
        if self.paused_until is None:
            return False
        
        if time.time() < self.paused_until:
            return True
        
        # Cooldown expired, reset
        self.paused_until = None
        logger.info("Circuit breaker cooldown expired, trading resumed")
        return False
    
    def _check_daily_drawdown(self, current_pnl: float) -> bool:
        """
        Check if daily drawdown exceeds threshold.
        
        Args:
            current_pnl: Current PnL
        
        Returns:
            True if drawdown limit exceeded
        """
        now = datetime.now()
        
        # Reset daily tracking at start of new day
        if self.daily_start_time is None or now.date() > self.daily_start_time.date():
            self.daily_start_pnl = current_pnl
            self.daily_start_time = now
            self.max_daily_pnl = current_pnl
            return False
        
        # Update max daily PnL
        if self.max_daily_pnl is None or current_pnl > self.max_daily_pnl:
            self.max_daily_pnl = current_pnl
        
        # Compute drawdown from max
        if self.max_daily_pnl is None or self.max_daily_pnl == 0:
            return False
        
        drawdown_pct = ((self.max_daily_pnl - current_pnl) / abs(self.max_daily_pnl)) * 100.0
        
        if drawdown_pct > self.max_daily_drawdown_pct:
            logger.critical(
                f"Daily drawdown limit exceeded: {drawdown_pct:.2f}% > {self.max_daily_drawdown_pct}%"
            )
            return True
        
        return False
    
    def _trigger_circuit_breaker(self) -> None:
        """Trigger circuit breaker and set cooldown period."""
        self.paused_until = time.time() + self.circuit_breaker_cooldown_sec
        logger.critical(
            f"Circuit breaker triggered. Trading paused until "
            f"{datetime.fromtimestamp(self.paused_until)}"
        )
    
    def reset_daily_tracking(self) -> None:
        """Reset daily PnL tracking (for testing or manual reset)."""
        self.daily_start_pnl = None
        self.daily_start_time = None
        self.max_daily_pnl = None
        logger.info("Daily tracking reset")

