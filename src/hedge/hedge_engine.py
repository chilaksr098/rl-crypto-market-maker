"""Cross-venue hedging engine for inventory risk management."""

from typing import Dict, Optional
from datetime import datetime, timedelta
from src.config import MAX_HEDGE_PER_MIN
from src.utils.logger import get_logger

logger = get_logger(__name__)


class HedgeEngine:
    """
    Hedging engine to neutralize inventory risk.
    
    Chooses between spot and perpetual futures based on cost estimates.
    """
    
    def __init__(self, max_hedge_per_min: float = MAX_HEDGE_PER_MIN):
        """
        Initialize hedge engine.
        
        Args:
            max_hedge_per_min: Maximum hedge size per minute (rate limit)
        """
        self.max_hedge_per_min = max_hedge_per_min
        self.hedge_history: list = []  # Track recent hedges for rate limiting
    
    def hedge(
        self,
        inventory: float,
        symbol: str,
        mid_price: float,
        spot_fee_bps: float = 2.0,
        perp_fee_bps: float = 2.0,
        funding_rate_bps: float = 1.0,
    ) -> Dict:
        """
        Decide on hedge strategy and return hedge order details.
        
        Args:
            inventory: Current inventory to hedge (signed)
            symbol: Trading pair
            mid_price: Current mid-price
            spot_fee_bps: Spot trading fee in basis points
            perp_fee_bps: Perpetual futures fee in basis points
            funding_rate_bps: Estimated funding rate in basis points
        
        Returns:
            Dict with hedge decision: {'venue': 'spot'|'perp', 'side': 'buy'|'sell', 'size': float, 'cost_estimate': float}
        """
        if abs(inventory) < 0.01:  # No hedge needed
            return {
                "venue": None,
                "side": None,
                "size": 0.0,
                "cost_estimate": 0.0,
                "reason": "inventory_neutral",
            }
        
        # Check rate limit
        if not self._check_rate_limit(abs(inventory)):
            return {
                "venue": None,
                "side": None,
                "size": 0.0,
                "cost_estimate": 0.0,
                "reason": "rate_limit_exceeded",
            }
        
        # Determine hedge side (opposite of inventory)
        hedge_side = "sell" if inventory > 0 else "buy"
        hedge_size = abs(inventory)
        
        # Estimate costs
        # Spot: fee only
        spot_cost = (spot_fee_bps / 10000.0) * hedge_size * mid_price
        
        # Perpetual: fee + funding (if holding)
        perp_cost = (perp_fee_bps / 10000.0) * hedge_size * mid_price
        # Add estimated funding cost (simplified: assume 8-hour funding period)
        funding_cost = (funding_rate_bps / 10000.0) * hedge_size * mid_price * 0.33  # Rough estimate
        perp_total_cost = perp_cost + funding_cost
        
        # Choose cheaper venue
        if spot_cost <= perp_total_cost:
            venue = "spot"
            cost_estimate = spot_cost
        else:
            venue = "perp"
            cost_estimate = perp_total_cost
        
        # Record hedge
        self.hedge_history.append({
            "timestamp": datetime.now(),
            "size": hedge_size,
            "venue": venue,
        })
        
        logger.info(
            f"Hedge decision: {hedge_side} {hedge_size} {symbol} on {venue} "
            f"(cost estimate: ${cost_estimate:.2f})"
        )
        
        return {
            "venue": venue,
            "side": hedge_side,
            "size": hedge_size,
            "cost_estimate": cost_estimate,
            "reason": "inventory_hedge",
        }
    
    def _check_rate_limit(self, hedge_size: float) -> bool:
        """
        Check if hedge size is within rate limit.
        
        Args:
            hedge_size: Size of proposed hedge
        
        Returns:
            True if within rate limit
        """
        # Remove hedges older than 1 minute
        cutoff = datetime.now() - timedelta(minutes=1)
        self.hedge_history = [
            h for h in self.hedge_history
            if h["timestamp"] > cutoff
        ]
        
        # Sum recent hedge sizes
        recent_hedge_total = sum(h["size"] for h in self.hedge_history)
        
        if recent_hedge_total + hedge_size > self.max_hedge_per_min:
            logger.warning(
                f"Rate limit exceeded: {recent_hedge_total + hedge_size} > {self.max_hedge_per_min}"
            )
            return False
        
        return True
    
    def simulate_hedge(
        self,
        inventory: float,
        symbol: str,
        mid_price: float,
    ) -> Dict:
        """
        Simulate hedge for backtesting (no actual execution).
        
        Args:
            inventory: Current inventory
            symbol: Trading pair
            mid_price: Current mid-price
        
        Returns:
            Hedge decision dict
        """
        return self.hedge(inventory, symbol, mid_price)

