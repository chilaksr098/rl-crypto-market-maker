"""Real-time market data ingestion from exchanges."""

import asyncio
import time
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import argparse
from src.exchange.ccxt_client import CCXTClient
from src.config import DEFAULT_SYMBOL
from src.utils.logger import get_logger

logger = get_logger(__name__)


def stream_to_parquet(
    symbol: str,
    out_dir: str,
    depth: int = 10,
    snapshot_interval_ms: int = 1000,
    max_duration_seconds: Optional[int] = None,
) -> None:
    """
    Stream market data to parquet files.
    
    Fetches orderbook snapshots and trades periodically, writes hourly parquet files.
    
    Args:
        symbol: Trading pair (e.g., 'BTC/USDT')
        out_dir: Output directory for parquet files
        depth: Orderbook depth to fetch
        snapshot_interval_ms: Milliseconds between snapshots
        max_duration_seconds: Maximum duration to run (None = infinite)
    """
    logger.info(f"Starting data ingestion for {symbol}")
    
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    
    client = CCXTClient()
    client.connect()
    
    records: List[Dict[str, Any]] = []
    last_timestamp: Optional[int] = None
    start_time = time.time()
    current_hour_file: Optional[str] = None
    file_start_ts: Optional[int] = None
    
    try:
        while True:
            # Check duration limit
            if max_duration_seconds and (time.time() - start_time) > max_duration_seconds:
                logger.info("Reached maximum duration, stopping ingestion")
                break
            
            current_ts_ms = int(time.time() * 1000)
            
            # Check for timestamp gaps (reconnect detection)
            if last_timestamp and current_ts_ms < last_timestamp:
                logger.warning(f"Non-monotonic timestamp detected: {current_ts_ms} < {last_timestamp}")
            
            last_timestamp = current_ts_ms
            
            # Determine current hour file
            current_hour = datetime.fromtimestamp(current_ts_ms / 1000).strftime("%Y%m%d_%H")
            hour_file = out_path / f"{symbol.replace('/', '_')}_{current_hour}.parquet"
            
            # Flush previous hour if changed
            if current_hour_file and current_hour_file != str(hour_file) and records:
                _flush_records(records, current_hour_file)
                records = []
            
            current_hour_file = str(hour_file)
            if file_start_ts is None:
                file_start_ts = current_ts_ms
            
            # Fetch orderbook snapshot
            try:
                orderbook = client.fetch_orderbook(symbol, depth=depth)
                
                records.append({
                    "ts": current_ts_ms,
                    "type": "snapshot",
                    "bids": orderbook["bids"][:depth],
                    "asks": orderbook["asks"][:depth],
                    "trade_price": None,
                    "trade_size": None,
                    "trade_side": None,
                })
                
                # Fetch recent trades
                trades = client.fetch_trades(symbol, since=file_start_ts, limit=100)
                for trade in trades:
                    # Avoid duplicates
                    if not any(r.get("trade_price") == trade["price"] and 
                              abs(r.get("ts", 0) - trade["timestamp"]) < 1000 
                              for r in records[-100:]):
                        records.append({
                            "ts": trade["timestamp"],
                            "type": "trade",
                            "bids": None,
                            "asks": None,
                            "trade_price": trade["price"],
                            "trade_size": trade["amount"],
                            "trade_side": trade["side"],
                        })
                
            except Exception as e:
                logger.error(f"Error fetching data: {e}")
                # Continue on error, will retry next iteration
            
            # Sleep until next snapshot
            time.sleep(snapshot_interval_ms / 1000.0)
            
            # Flush if we have many records (memory management)
            if len(records) > 10000:
                _flush_records(records, current_hour_file, append=True)
                records = []
    
    except KeyboardInterrupt:
        logger.info("Ingestion interrupted by user")
    finally:
        # Flush remaining records
        if records and current_hour_file:
            _flush_records(records, current_hour_file, append=True)
        logger.info("Data ingestion stopped")


def _flush_records(records: List[Dict[str, Any]], file_path: str, append: bool = False) -> None:
    """
    Write records to parquet file.
    
    Args:
        records: List of record dicts
        file_path: Output file path
        append: If True, append to existing file; otherwise overwrite
    """
    if not records:
        return
    
    df = pd.DataFrame(records)
    df = df.sort_values("ts").reset_index(drop=True)
    
    file_path_obj = Path(file_path)
    
    if append and file_path_obj.exists():
        # Read existing and merge
        existing_df = pd.read_parquet(file_path_obj)
        df = pd.concat([existing_df, df], ignore_index=True)
        df = df.drop_duplicates(subset=["ts", "type"], keep="last")
        df = df.sort_values("ts").reset_index(drop=True)
    
    df.to_parquet(file_path_obj, index=False)
    logger.info(f"Flushed {len(records)} records to {file_path}")


def main():
    """CLI entry point for data ingestion."""
    parser = argparse.ArgumentParser(description="Ingest market data to parquet")
    parser.add_argument("--symbol", type=str, default=DEFAULT_SYMBOL,
                       help="Trading pair symbol")
    parser.add_argument("--out_dir", type=str, default="data/raw",
                       help="Output directory for parquet files")
    parser.add_argument("--depth", type=int, default=10,
                       help="Orderbook depth")
    parser.add_argument("--interval_ms", type=int, default=1000,
                       help="Snapshot interval in milliseconds")
    parser.add_argument("--max_duration", type=int, default=None,
                       help="Maximum duration in seconds (None = infinite)")
    
    args = parser.parse_args()
    
    stream_to_parquet(
        symbol=args.symbol,
        out_dir=args.out_dir,
        depth=args.depth,
        snapshot_interval_ms=args.interval_ms,
        max_duration_seconds=args.max_duration,
    )


if __name__ == "__main__":
    main()

