"""Synthetic market data generation for testing and demos."""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional
import argparse
from src.utils.logger import get_logger

logger = get_logger(__name__)


def generate_synthetic_data(
    output_path: str,
    hours: float = 1.0,
    symbol: str = "BTC/USDT",
    initial_price: float = 50000.0,
    tick_size: float = 0.01,
    base_volume: float = 1.0,
) -> None:
    """
    Generate synthetic L2 orderbook and trade data.
    
    Uses geometric Brownian motion for mid-price with Poisson trade arrivals.
    
    Args:
        output_path: Path to save parquet file
        hours: Number of hours of data to generate
        symbol: Trading pair symbol
        initial_price: Starting mid-price
        tick_size: Minimum price increment
        base_volume: Base trade volume scale
    """
    logger.info(f"Generating {hours} hours of synthetic data for {symbol}")
    
    # Time parameters
    total_seconds = int(hours * 3600)
    timestep_ms = 100  # 100ms snapshots
    num_snapshots = total_seconds * 10  # 10 snapshots per second
    
    # Market parameters
    volatility = 0.02  # 2% volatility per hour
    drift = 0.0  # No drift
    spread_bps = 5  # 5 basis points spread
    depth_levels = 10
    
    # Generate timestamps
    timestamps = np.arange(0, num_snapshots) * timestep_ms
    
    # Generate mid-price using GBM
    dt = timestep_ms / 1000.0 / 3600.0  # Convert to hours
    random_shocks = np.random.normal(0, 1, num_snapshots)
    returns = drift * dt + volatility * np.sqrt(dt) * random_shocks
    prices = initial_price * np.exp(np.cumsum(returns))
    
    # Generate orderbook snapshots
    records = []
    trade_id = 0
    
    for i, (ts, mid_price) in enumerate(zip(timestamps, prices)):
        # Spread
        spread = mid_price * spread_bps / 10000.0
        
        # Generate bid/ask levels
        bids = []
        asks = []
        
        for level in range(1, depth_levels + 1):
            # Bid side (below mid)
            bid_offset = level * spread / depth_levels
            bid_price = mid_price - bid_offset
            bid_price = round(bid_price / tick_size) * tick_size
            bid_size = np.random.lognormal(0, 0.5) * base_volume / level
            bids.append([float(bid_price), float(bid_size)])
            
            # Ask side (above mid)
            ask_offset = level * spread / depth_levels
            ask_price = mid_price + ask_offset
            ask_price = round(ask_price / tick_size) * tick_size
            ask_size = np.random.lognormal(0, 0.5) * base_volume / level
            asks.append([float(ask_price), float(ask_size)])
        
        # Generate trades (Poisson process, ~1 trade per second on average)
        if np.random.random() < 0.1:  # 10% chance per snapshot = ~1/sec
            trade_side = np.random.choice(["buy", "sell"])
            # Trade near mid with some randomness
            trade_offset = np.random.normal(0, spread / 4)
            if trade_side == "buy":
                trade_price = mid_price + abs(trade_offset)
            else:
                trade_price = mid_price - abs(trade_offset)
            trade_price = round(trade_price / tick_size) * tick_size
            trade_size = np.random.lognormal(0, 0.3) * base_volume
            
            records.append({
                "ts": int(ts),
                "type": "trade",
                "bids": None,
                "asks": None,
                "trade_price": float(trade_price),
                "trade_size": float(trade_size),
                "trade_side": trade_side,
            })
            trade_id += 1
        
        # Orderbook snapshot (every snapshot)
        records.append({
            "ts": int(ts),
            "type": "snapshot",
            "bids": bids,
            "asks": asks,
            "trade_price": None,
            "trade_size": None,
            "trade_side": None,
        })
    
    # Create DataFrame
    df = pd.DataFrame(records)
    df = df.sort_values("ts").reset_index(drop=True)
    
    # Save to parquet
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)
    
    logger.info(f"Generated {len(df)} records ({len(df[df['type']=='trade'])} trades) saved to {output_path}")


def main():
    """CLI entry point for synthetic data generation."""
    parser = argparse.ArgumentParser(description="Generate synthetic market data")
    parser.add_argument("--output", type=str, default="data/synthetic/demo_data.parquet",
                       help="Output parquet file path")
    parser.add_argument("--hours", type=float, default=1.0,
                       help="Hours of data to generate")
    parser.add_argument("--symbol", type=str, default="BTC/USDT",
                       help="Trading pair symbol")
    parser.add_argument("--initial_price", type=float, default=50000.0,
                       help="Initial mid-price")
    
    args = parser.parse_args()
    
    generate_synthetic_data(
        output_path=args.output,
        hours=args.hours,
        symbol=args.symbol,
        initial_price=args.initial_price,
    )


if __name__ == "__main__":
    main()

