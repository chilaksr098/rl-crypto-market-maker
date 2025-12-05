"""Backtesting engine for market making strategies."""

import argparse
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Dict, List, Optional, Callable
from src.env.live_env import LiveMMEnv
from src.agent.rl_agent import RLAgent
from src.utils.logger import get_logger

logger = get_logger(__name__)


class BacktestRunner:
    """
    Backtest runner for market making strategies.
    
    Replays historical data and evaluates RL or rule-based policies.
    """
    
    def __init__(
        self,
        data_path: str,
        policy: Optional[Callable] = None,
        model_path: Optional[str] = None,
    ):
        """
        Initialize backtest runner.
        
        Args:
            data_path: Path to parquet file with historical data
            policy: Optional callable that takes observation and returns action
            model_path: Optional path to RL model (if using RL policy)
        """
        self.data_path = data_path
        self.policy = policy
        self.model_path = model_path
        self.agent: Optional[RLAgent] = None
        
        if model_path:
            # Load RL agent
            env = LiveMMEnv(
                sim_mode=True,
                historical_data_path=data_path,
            )
            self.agent = RLAgent(env=env, model_path=model_path)
            self.policy = lambda obs: self.agent.predict(obs, deterministic=True)[0]
    
    def run(
        self,
        symbol: str = "BTC/USDT",
        max_steps: Optional[int] = None,
    ) -> Dict:
        """
        Run backtest.
        
        Args:
            symbol: Trading pair
            max_steps: Maximum number of steps (None = all data)
        
        Returns:
            Dict with metrics and results
        """
        logger.info(f"Starting backtest on {self.data_path}")
        
        # Create environment
        env = LiveMMEnv(
            symbol=symbol,
            sim_mode=True,
            historical_data_path=self.data_path,
        )
        
        obs, info = env.reset()
        
        # Track metrics
        pnl_history: List[float] = []
        inventory_history: List[float] = []
        fills_history: List[Dict] = []
        step_count = 0
        
        done = False
        truncated = False
        
        while not (done or truncated):
            if max_steps and step_count >= max_steps:
                break
            
            # Get action from policy
            if self.policy:
                action = self.policy(obs)
            else:
                # Default: rule-based policy (mid-price quotes)
                action = np.array([-0.0005, 0.0005, 0.5, 0.5, 0.0], dtype=np.float32)
            
            # Step environment
            obs, reward, done, truncated, info = env.step(action)
            
            # Record metrics
            pnl_history.append(info["pnl"])
            inventory_history.append(info["inventory"])
            if "fills" in info:
                fills_history.extend(info["fills"])
            
            step_count += 1
        
        # Compute final metrics
        final_pnl = pnl_history[-1] if pnl_history else 0.0
        max_pnl = max(pnl_history) if pnl_history else 0.0
        min_pnl = min(pnl_history) if pnl_history else 0.0
        max_drawdown = max_pnl - min_pnl if pnl_history else 0.0
        
        total_trades = len(fills_history)
        total_volume = sum(f["size"] for f in fills_history)
        
        metrics = {
            "final_pnl": float(final_pnl),
            "max_pnl": float(max_pnl),
            "min_pnl": float(min_pnl),
            "max_drawdown": float(max_drawdown),
            "total_trades": total_trades,
            "total_volume": float(total_volume),
            "steps": step_count,
            "sharpe_ratio": self._compute_sharpe(pnl_history),
        }
        
        results = {
            "metrics": metrics,
            "pnl_history": pnl_history,
            "inventory_history": inventory_history,
            "fills_history": fills_history,
        }
        
        logger.info(f"Backtest completed: Final PnL = ${final_pnl:.2f}, Trades = {total_trades}")
        
        return results
    
    def _compute_sharpe(self, returns: List[float], risk_free_rate: float = 0.0) -> float:
        """Compute Sharpe ratio from returns."""
        if len(returns) < 2:
            return 0.0
        
        returns_array = np.array(returns)
        if len(returns_array) < 2:
            return 0.0
        
        # Compute period returns
        period_returns = np.diff(returns_array)
        
        if np.std(period_returns) == 0:
            return 0.0
        
        sharpe = (np.mean(period_returns) - risk_free_rate) / np.std(period_returns)
        return float(sharpe)
    
    def save_results(self, results: Dict, output_dir: str) -> None:
        """
        Save backtest results to files.
        
        Args:
            results: Results dict from run()
            output_dir: Output directory
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        # Save metrics JSON
        metrics_file = output_path / "metrics.json"
        with open(metrics_file, "w") as f:
            json.dump(results["metrics"], f, indent=2)
        logger.info(f"Metrics saved to {metrics_file}")
        
        # Generate plots
        self._plot_results(results, output_path)
    
    def _plot_results(self, results: Dict, output_dir: Path) -> None:
        """Generate visualization plots."""
        pnl_history = results["pnl_history"]
        inventory_history = results["inventory_history"]
        fills_history = results["fills_history"]
        
        # PnL plot
        plt.figure(figsize=(12, 6))
        plt.plot(pnl_history)
        plt.title("PnL Over Time")
        plt.xlabel("Step")
        plt.ylabel("PnL ($)")
        plt.grid(True)
        plt.tight_layout()
        plt.savefig(output_dir / "pnl.png", dpi=150)
        plt.close()
        
        # Inventory plot
        plt.figure(figsize=(12, 6))
        plt.plot(inventory_history)
        plt.title("Inventory Over Time")
        plt.xlabel("Step")
        plt.ylabel("Inventory (units)")
        plt.grid(True)
        plt.tight_layout()
        plt.savefig(output_dir / "inventory.png", dpi=150)
        plt.close()
        
        # Fills heatmap (if we have fills)
        if fills_history:
            fills_df = pd.DataFrame(fills_history)
            if "price" in fills_df.columns and "side" in fills_df.columns:
                plt.figure(figsize=(12, 6))
                buy_fills = fills_df[fills_df["side"] == "buy"]
                sell_fills = fills_df[fills_df["side"] == "sell"]
                
                plt.scatter(range(len(buy_fills)), buy_fills["price"], 
                           c="green", alpha=0.5, label="Buy", s=10)
                plt.scatter(range(len(sell_fills)), sell_fills["price"], 
                           c="red", alpha=0.5, label="Sell", s=10)
                plt.title("Fill Prices")
                plt.xlabel("Fill Index")
                plt.ylabel("Price")
                plt.legend()
                plt.grid(True)
                plt.tight_layout()
                plt.savefig(output_dir / "fills_heatmap.png", dpi=150)
                plt.close()
        
        logger.info(f"Plots saved to {output_dir}")


def main():
    """CLI entry point for backtesting."""
    parser = argparse.ArgumentParser(description="Run backtest")
    parser.add_argument("--data", type=str, required=True, help="Path to historical data parquet")
    parser.add_argument("--model", type=str, default=None, help="Path to RL model (optional)")
    parser.add_argument("--output", type=str, default="results/", help="Output directory")
    parser.add_argument("--symbol", type=str, default="BTC/USDT", help="Trading pair")
    parser.add_argument("--max_steps", type=int, default=None, help="Maximum steps")
    
    args = parser.parse_args()
    
    runner = BacktestRunner(
        data_path=args.data,
        model_path=args.model,
    )
    
    results = runner.run(symbol=args.symbol, max_steps=args.max_steps)
    runner.save_results(results, args.output)


if __name__ == "__main__":
    main()

