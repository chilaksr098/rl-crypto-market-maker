"""Toxicity detection model for adverse selection risk."""

import numpy as np
import pandas as pd
from typing import Any, Optional, Tuple
import joblib
from pathlib import Path
from src.utils.logger import get_logger

logger = get_logger(__name__)


def featurize(window_df: pd.DataFrame, lookback_seconds: int = 5) -> np.ndarray:
    """
    Extract features from a window of market data for toxicity prediction.
    
    Features:
    - Volume imbalance (bid volume - ask volume) / total volume
    - Signed volume (buy volume - sell volume)
    - Spread (ask - bid) / mid
    - Depth change (change in total depth)
    - Trade rate (trades per second)
    - Short-term realized volatility
    
    Args:
        window_df: DataFrame with columns: ts, type, bids, asks, trade_price, trade_size, trade_side
        lookback_seconds: Lookback window in seconds for feature computation
    
    Returns:
        Feature array of shape (n_samples, n_features)
    """
    if window_df.empty:
        return np.array([]).reshape(0, 10)
    
    # Sort by timestamp
    window_df = window_df.sort_values("ts").reset_index(drop=True)
    
    features_list = []
    
    for idx in range(len(window_df)):
        # Get lookback window
        current_ts = window_df.iloc[idx]["ts"]
        window_start_ts = current_ts - (lookback_seconds * 1000)
        window_data = window_df[window_df["ts"] >= window_start_ts].iloc[:idx+1]
        
        if len(window_data) < 2:
            # Not enough data, use zeros
            features_list.append([0.0] * 10)
            continue
        
        # Get latest snapshot
        snapshots = window_data[window_data["type"] == "snapshot"]
        if snapshots.empty:
            features_list.append([0.0] * 10)
            continue
        
        latest_snapshot = snapshots.iloc[-1]
        bids = latest_snapshot["bids"] if latest_snapshot["bids"] is not None and (isinstance(latest_snapshot["bids"], list) or len(latest_snapshot["bids"]) > 0) else []
        asks = latest_snapshot["asks"] if latest_snapshot["asks"] is not None and (isinstance(latest_snapshot["asks"], list) or len(latest_snapshot["asks"]) > 0) else []
        
        if not bids or not asks:
            features_list.append([0.0] * 10)
            continue
        
        # Compute mid-price
        best_bid = bids[0][0] if bids else 0
        best_ask = asks[0][0] if asks else 0
        mid_price = (best_bid + best_ask) / 2.0 if (best_bid and best_ask) else 0
        
        if mid_price == 0:
            features_list.append([0.0] * 10)
            continue
        
        # 1. Volume imbalance
        bid_volume = sum(b[1] for b in bids)
        ask_volume = sum(a[1] for a in asks)
        total_volume = bid_volume + ask_volume
        volume_imbalance = (bid_volume - ask_volume) / total_volume if total_volume > 0 else 0.0
        
        # 2. Spread
        spread = (best_ask - best_bid) / mid_price if mid_price > 0 else 0.0
        
        # 3. Signed volume (from trades in window)
        trades = window_data[window_data["type"] == "trade"]
        buy_volume = trades[trades["trade_side"] == "buy"]["trade_size"].sum()
        sell_volume = trades[trades["trade_side"] == "sell"]["trade_size"].sum()
        signed_volume = (buy_volume - sell_volume) / (buy_volume + sell_volume + 1e-8)
        
        # 4. Depth change
        if len(snapshots) > 1:
            prev_snapshot = snapshots.iloc[-2]
            prev_bids_val = prev_snapshot["bids"]
            prev_asks_val = prev_snapshot["asks"]
            prev_bids = prev_bids_val if prev_bids_val is not None and (isinstance(prev_bids_val, list) or (hasattr(prev_bids_val, '__len__') and len(prev_bids_val) > 0)) else []
            prev_asks = prev_asks_val if prev_asks_val is not None and (isinstance(prev_asks_val, list) or (hasattr(prev_asks_val, '__len__') and len(prev_asks_val) > 0)) else []
            prev_total_depth = sum(b[1] for b in prev_bids) + sum(a[1] for a in prev_asks)
            current_total_depth = total_volume
            depth_change = (current_total_depth - prev_total_depth) / (prev_total_depth + 1e-8)
        else:
            depth_change = 0.0
        
        # 5. Trade rate
        window_duration_sec = (window_data.iloc[-1]["ts"] - window_data.iloc[0]["ts"]) / 1000.0
        trade_rate = len(trades) / (window_duration_sec + 1e-8)
        
        # 6. Realized volatility (from mid-price changes in snapshots)
        if len(snapshots) > 1:
            mid_prices = []
            for _, snap in snapshots.iterrows():
                snap_bids_val = snap["bids"]
                snap_asks_val = snap["asks"]
                snap_bids = snap_bids_val if snap_bids_val is not None and (isinstance(snap_bids_val, list) or (hasattr(snap_bids_val, '__len__') and len(snap_bids_val) > 0)) else []
                snap_asks = snap_asks_val if snap_asks_val is not None and (isinstance(snap_asks_val, list) or (hasattr(snap_asks_val, '__len__') and len(snap_asks_val) > 0)) else []
                if snap_bids and snap_asks:
                    snap_mid = (snap_bids[0][0] + snap_asks[0][0]) / 2.0
                    mid_prices.append(snap_mid)
            
            if len(mid_prices) > 1:
                returns = np.diff(mid_prices) / mid_prices[:-1]
                realized_vol = np.std(returns) if len(returns) > 0 else 0.0
            else:
                realized_vol = 0.0
        else:
            realized_vol = 0.0
        
        # Additional features
        # 7. Best bid size
        best_bid_size = bids[0][1] if bids else 0.0
        
        # 8. Best ask size
        best_ask_size = asks[0][1] if asks else 0.0
        
        # 9. Total depth
        total_depth = total_volume
        
        # 10. Price level (normalized)
        price_level = mid_price / 50000.0  # Normalize by typical BTC price
        
        features_list.append([
            volume_imbalance,
            signed_volume,
            spread,
            depth_change,
            trade_rate,
            realized_vol,
            best_bid_size,
            best_ask_size,
            total_depth,
            price_level,
        ])
    
    return np.array(features_list)


def load_pipeline(path: str) -> Any:
    """
    Load trained toxicity model pipeline.
    
    Args:
        path: Path to saved model (.pkl file)
    
    Returns:
        Loaded model pipeline
    """
    path_obj = Path(path)
    if not path_obj.exists():
        logger.warning(f"Model file not found at {path}, returning None")
        return None
    
    try:
        pipeline = joblib.load(path)
        logger.info(f"Loaded toxicity model from {path}")
        return pipeline
    except Exception as e:
        logger.error(f"Error loading model from {path}: {e}")
        raise


def predict_toxicity(pipeline: Any, features: np.ndarray) -> float:
    """
    Predict toxicity score for given features.
    
    Args:
        pipeline: Trained model pipeline
        features: Feature array of shape (n_samples, n_features) or (n_features,)
    
    Returns:
        Toxicity score(s) between 0.0 (safe) and 1.0 (toxic)
    """
    if pipeline is None:
        logger.warning("Pipeline is None, returning default toxicity score 0.5")
        return 0.5
    
    try:
        # Handle single sample
        if features.ndim == 1:
            features = features.reshape(1, -1)
        
        # Predict probability of toxic class
        if hasattr(pipeline, "predict_proba"):
            proba = pipeline.predict_proba(features)
            # Assume class 1 is toxic
            if proba.shape[1] > 1:
                toxicity = proba[:, 1]
            else:
                toxicity = proba[:, 0]
        else:
            # Fallback to predict
            toxicity = pipeline.predict(features)
            # Normalize to [0, 1] if needed
            if toxicity.max() > 1.0 or toxicity.min() < 0.0:
                toxicity = (toxicity - toxicity.min()) / (toxicity.max() - toxicity.min() + 1e-8)
        
        # Return scalar if single sample
        if len(toxicity) == 1:
            return float(toxicity[0])
        return toxicity
        
    except Exception as e:
        logger.error(f"Error predicting toxicity: {e}")
        return 0.5  # Default to moderate toxicity on error

