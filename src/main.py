"""Main CLI entry point for MMX Real."""

import argparse
import sys
from pathlib import Path
from src.data.ingest import stream_to_parquet
from src.data.synthetic_data import generate_synthetic_data
from src.agent.train import train_agent
from src.backtest.backtest import BacktestRunner
from src.exchange.ccxt_client import CCXTClient
from src.execution.executor import Executor
from src.env.live_env import LiveMMEnv
from src.agent.rl_agent import RLAgent
from src.config import DEFAULT_SYMBOL, MODE
from src.utils.logger import get_logger

logger = get_logger(__name__)


def cmd_ingest(args):
    """Handle ingest subcommand."""
    stream_to_parquet(
        symbol=args.symbol,
        out_dir=args.out_dir,
        depth=args.depth,
        snapshot_interval_ms=args.interval_ms,
        max_duration_seconds=args.max_duration,
    )


def cmd_train_toxicity(args):
    """Handle train_toxicity subcommand."""
    logger.info("Training toxicity model - please use the Jupyter notebook: notebooks/train_toxicity.ipynb")
    logger.info("Or run: jupyter notebook notebooks/train_toxicity.ipynb")
    # Could implement CLI version here if needed
    return


def cmd_train_rl(args):
    """Handle train_rl subcommand."""
    train_agent(
        config_path=args.config,
        timesteps=args.timesteps,
        output_dir=args.output_dir,
    )


def cmd_paper_run(args):
    """Handle paper_run subcommand."""
    logger.info(f"Starting paper trading in {args.mode} mode for {args.symbol}")
    
    # Initialize components (only needed for testnet/live mode)
    client = None
    executor = None
    if args.mode != "sandbox":
        client = CCXTClient()
        client.connect()
        executor = Executor(client, mode=args.mode)
    
    # Create environment
    env = LiveMMEnv(
        symbol=args.symbol,
        sim_mode=(args.mode == "sandbox"),  # Use sim for sandbox, live for testnet
        historical_data_path=args.data if args.mode == "sandbox" else None,
    )
    
    # Load RL agent if model provided
    agent = None
    if args.model:
        agent = RLAgent(env=env, model_path=args.model)
        logger.info(f"Loaded RL model from {args.model}")
    else:
        logger.warning("No model provided, using default rule-based policy")
    
    # Main trading loop
    obs, info = env.reset()
    step_count = 0
    
    try:
        while True:
            # Get action
            if agent:
                action, _ = agent.predict(obs, deterministic=True)
            else:
                # Default rule-based: quote at mid ± spread
                action = env.action_space.sample()  # Random for demo
            
            # Step environment
            obs, reward, done, truncated, info = env.step(action)
            
            # Extract quote from action
            mid_price = info["mid_price"]
            bid_offset_pct = float(action[0])
            ask_offset_pct = float(action[1])
            bid_size_frac = float(action[2])
            ask_size_frac = float(action[3])
            
            bid_price = mid_price * (1.0 + bid_offset_pct)
            ask_price = mid_price * (1.0 + ask_offset_pct)
            bid_size = bid_size_frac * env.max_quote_size
            ask_size = ask_size_frac * env.max_quote_size
            
            # Place quotes via executor (only in testnet/live mode)
            if args.mode != "sandbox" and executor:
                try:
                    executor.create_quote(
                        symbol=args.symbol,
                        bid_price=bid_price,
                        bid_size=bid_size,
                        ask_price=ask_price,
                        ask_size=ask_size,
                    )
                except Exception as e:
                    logger.error(f"Error placing quote: {e}")
            
            # Log status
            if step_count % 100 == 0:
                logger.info(
                    f"Step {step_count}: PnL=${info['pnl']:.2f}, "
                    f"Inventory={info['inventory']:.4f}, "
                    f"Toxicity={info['toxicity']:.4f}"
                )
            
            step_count += 1
            
            if done or truncated:
                logger.info("Episode completed, resetting")
                obs, info = env.reset()
    
    except KeyboardInterrupt:
        logger.info("Trading loop interrupted by user")
        if executor:
            executor.cancel_all()
    except Exception as e:
        logger.error(f"Error in trading loop: {e}")
        if executor:
            executor.emergency_kill_switch()
        raise


def cmd_dashboard(args):
    """Handle dashboard subcommand."""
    import subprocess
    import os
    
    dashboard_path = Path(__file__).parent / "dashboard" / "dashboard_app.py"
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(dashboard_path),
        "--server.port",
        str(args.port),
    ]
    
    logger.info(f"Starting dashboard on port {args.port}")
    logger.info(f"Command: {' '.join(cmd)}")
    
    subprocess.run(cmd)


def cmd_backtest(args):
    """Handle backtest subcommand."""
    runner = BacktestRunner(
        data_path=args.data,
        model_path=args.model,
    )
    
    results = runner.run(symbol=args.symbol, max_steps=args.max_steps)
    runner.save_results(results, args.output)
    
    logger.info(f"Backtest completed. Results saved to {args.output}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="MMX Real - Production-capable crypto market making system",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Ingest command
    ingest_parser = subparsers.add_parser("ingest", help="Ingest market data")
    ingest_parser.add_argument("--symbol", type=str, default=DEFAULT_SYMBOL, help="Trading pair")
    ingest_parser.add_argument("--out_dir", type=str, default="data/raw", help="Output directory")
    ingest_parser.add_argument("--depth", type=int, default=10, help="Orderbook depth")
    ingest_parser.add_argument("--interval_ms", type=int, default=1000, help="Snapshot interval (ms)")
    ingest_parser.add_argument("--max_duration", type=int, default=None, help="Max duration (seconds)")
    ingest_parser.set_defaults(func=cmd_ingest)
    
    # Train toxicity command
    tox_parser = subparsers.add_parser("train_toxicity", help="Train toxicity model")
    tox_parser.set_defaults(func=cmd_train_toxicity)
    
    # Train RL command
    train_parser = subparsers.add_parser("train_rl", help="Train RL agent")
    train_parser.add_argument("--config", type=str, default="configs/ppo_config.yaml", help="Config file")
    train_parser.add_argument("--timesteps", type=int, default=200000, help="Training timesteps")
    train_parser.add_argument("--output_dir", type=str, default="models/rl/", help="Output directory")
    train_parser.set_defaults(func=cmd_train_rl)
    
    # Paper run command
    paper_parser = subparsers.add_parser("paper_run", help="Run paper trading")
    paper_parser.add_argument("--mode", type=str, default="sandbox", choices=["sandbox", "testnet", "live"],
                             help="Trading mode")
    paper_parser.add_argument("--symbol", type=str, default=DEFAULT_SYMBOL, help="Trading pair")
    paper_parser.add_argument("--model", type=str, default=None, help="Path to RL model")
    paper_parser.add_argument("--data", type=str, default=None, help="Historical data path (for sandbox)")
    paper_parser.set_defaults(func=cmd_paper_run)
    
    # Dashboard command
    dash_parser = subparsers.add_parser("dashboard", help="Launch Streamlit dashboard")
    dash_parser.add_argument("--port", type=int, default=8501, help="Dashboard port")
    dash_parser.set_defaults(func=cmd_dashboard)
    
    # Backtest command
    backtest_parser = subparsers.add_parser("backtest", help="Run backtest")
    backtest_parser.add_argument("--data", type=str, required=True, help="Historical data path")
    backtest_parser.add_argument("--model", type=str, default=None, help="RL model path (optional)")
    backtest_parser.add_argument("--output", type=str, default="results/", help="Output directory")
    backtest_parser.add_argument("--symbol", type=str, default=DEFAULT_SYMBOL, help="Trading pair")
    backtest_parser.add_argument("--max_steps", type=int, default=None, help="Maximum steps")
    backtest_parser.set_defaults(func=cmd_backtest)
    
    # Parse arguments
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Execute command
    try:
        args.func(args)
    except Exception as e:
        logger.error(f"Error executing command: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

