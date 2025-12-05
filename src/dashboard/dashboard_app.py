"""Streamlit dashboard for real-time monitoring."""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path
import json
import time
from typing import Dict, Optional
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Page config
st.set_page_config(
    page_title="MMX Real - Market Making Dashboard",
    page_icon="📈",
    layout="wide",
)


def load_status() -> Optional[Dict]:
    """Load status from JSON file or return default."""
    status_file = Path("logs/status.json")
    if status_file.exists():
        try:
            with open(status_file, "r") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading status: {e}")
    
    # Return default status
    return {
        "pnl": 0.0,
        "inventory": 0.0,
        "mid_price": 50000.0,
        "toxicity": 0.5,
        "open_orders": [],
        "recent_fills": [],
        "mode": "sandbox",
    }


def main():
    """Main dashboard application."""
    st.title("📈 MMX Real - Market Making Dashboard")
    
    # Sidebar
    with st.sidebar:
        st.header("Controls")
        auto_refresh = st.checkbox("Auto Refresh", value=True)
        refresh_interval = st.slider("Refresh Interval (seconds)", 1, 60, 5)
        
        if st.button("🔄 Manual Refresh"):
            st.rerun()
        
        st.divider()
        st.header("Status")
        status = load_status()
        mode = status.get("mode", "unknown")
        mode_color = "🟢" if mode == "sandbox" else "🟡" if mode == "testnet" else "🔴"
        st.write(f"Mode: {mode_color} {mode.upper()}")
    
    # Main content
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        pnl = status.get("pnl", 0.0)
        pnl_color = "green" if pnl >= 0 else "red"
        st.metric("PnL", f"${pnl:,.2f}", delta=None)
    
    with col2:
        inventory = status.get("inventory", 0.0)
        st.metric("Inventory", f"{inventory:.4f}", delta=None)
    
    with col3:
        mid_price = status.get("mid_price", 0.0)
        st.metric("Mid Price", f"${mid_price:,.2f}", delta=None)
    
    with col4:
        toxicity = status.get("toxicity", 0.5)
        toxicity_color = "red" if toxicity > 0.65 else "orange" if toxicity > 0.5 else "green"
        st.metric("Toxicity", f"{toxicity:.4f}", delta=None)
    
    # Charts
    st.divider()
    st.header("Performance")
    
    # PnL chart (placeholder - would need historical data)
    fig_pnl = go.Figure()
    fig_pnl.add_trace(go.Scatter(
        x=[0],
        y=[pnl],
        mode="lines+markers",
        name="PnL",
        line=dict(color="blue"),
    ))
    fig_pnl.update_layout(
        title="PnL Over Time",
        xaxis_title="Time",
        yaxis_title="PnL ($)",
        height=300,
    )
    st.plotly_chart(fig_pnl, use_container_width=True)
    
    # Inventory chart
    fig_inv = go.Figure()
    fig_inv.add_trace(go.Scatter(
        x=[0],
        y=[inventory],
        mode="lines+markers",
        name="Inventory",
        line=dict(color="purple"),
    ))
    fig_inv.update_layout(
        title="Inventory Over Time",
        xaxis_title="Time",
        yaxis_title="Inventory (units)",
        height=300,
    )
    st.plotly_chart(fig_inv, use_container_width=True)
    
    # Open orders table
    st.divider()
    st.header("Open Orders")
    open_orders = status.get("open_orders", [])
    if open_orders:
        orders_df = pd.DataFrame(open_orders)
        st.dataframe(orders_df, use_container_width=True)
    else:
        st.info("No open orders")
    
    # Recent fills
    st.divider()
    st.header("Recent Fills")
    recent_fills = status.get("recent_fills", [])
    if recent_fills:
        fills_df = pd.DataFrame(recent_fills)
        st.dataframe(fills_df, use_container_width=True)
    else:
        st.info("No recent fills")
    
    # Auto refresh
    if auto_refresh:
        time.sleep(refresh_interval)
        st.rerun()


if __name__ == "__main__":
    main()

