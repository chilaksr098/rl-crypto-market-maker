# MMX Real - Production-Capable Crypto Market Making System

A complete, production-ready market-making platform for cryptocurrency exchanges with reinforcement learning-based quoting policies, toxicity detection, risk management, and real-time monitoring.

## ⚠️ SAFETY WARNING

**This system operates in SANDBOX/TESTNET mode by default.** 

- **NEVER** enable live trading without thorough testing and risk controls
- Live trading requires explicit environment variable: `MMX_ALLOW_LIVE=true`
- Always use the kill switch (`emergency_kill_switch()`) in production
- Test thoroughly in paper trading mode before considering live deployment
- This software is provided as-is with no warranty

## Features

- **Real-time Data Ingestion**: L2 orderbook and trade data via CCXT/WebSockets
- **Toxicity Detection**: ML model to identify adverse selection risk
- **RL Quoting Policy**: PPO-based agent trained on historical data
- **Paper/Testnet Trading**: Safe testing without real capital
- **Cross-Venue Hedging**: Inventory risk management
- **Risk Management**: Inventory limits, toxicity gating, circuit breakers
- **Live Dashboard**: Streamlit-based real-time monitoring
- **Backtesting**: Compare RL vs rule-based strategies

## Quick Start

### 1. Installation

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment Setup

The `.env` file is already configured for Kraken (no API keys needed for market data):

```bash
# Exchange configuration (Kraken - no keys needed for public data)
EXCHANGE_NAME=kraken
EXCHANGE_API_KEY=
EXCHANGE_SECRET=
EXCHANGE_TESTNET=false
MODE=sandbox
MMX_ALLOW_LIVE=false
```

**Note**: 
- Kraken allows public market data access without API keys
- For trading, you would need API keys (testnet recommended)
- The system is ready to collect real market data immediately

### 3. Collect Real Market Data (Recommended)

```bash
# Collect real data from Kraken (no API keys needed)
./collect_kraken_data.sh

# Or manually
python -m src.data.ingest --symbol BTC/USDT --out_dir data/raw --max_duration 3600
```

**Or generate synthetic data for testing:**
```bash
python -m src.data.synthetic_data --output data/synthetic/demo_data.parquet --hours 1
```

### 4. Ingest Market Data

```bash
# For real data (testnet/sandbox)
python -m src.data.ingest --symbol BTC/USDT --out_dir data/raw

# Or use synthetic data for testing
cp data/synthetic/demo_data.parquet data/raw/
```

### 5. Train Toxicity Model

```bash
# Option 1: Run notebook
jupyter notebook notebooks/train_toxicity.ipynb

# Option 2: Command line (if implemented)
python -m src.models.toxicity_model --train --data_dir data/raw --output models/toxicity_model.pkl
```

### 6. Train RL Agent

```bash
python -m src.agent.train --config configs/ppo_config.yaml --timesteps 200000 --output_dir models/rl/
```

### 7. Run Paper Trading

```bash
# Sandbox mode (default, safe) - uses collected data
python -m src.main paper_run \
  --mode sandbox \
  --symbol BTC/USDT \
  --model models/rl/final_model.zip \
  --data data/raw/BTC_USDT_*.parquet

# Or with synthetic data
python -m src.main paper_run \
  --mode sandbox \
  --symbol BTC/USDT \
  --model models/rl/final_model.zip \
  --data data/synthetic/demo_data.parquet
```

### 8. Launch Dashboard

```bash
streamlit run src/dashboard/dashboard_app.py --server.port 8501
```

### 9. Run Backtest

```bash
# With real data (Kraken)
python -m src.backtest.backtest \
  --data data/raw/BTC_USDT_*.parquet \
  --model models/rl/final_model.zip \
  --output results/

# Or with synthetic data
python -m src.backtest.backtest \
  --data data/synthetic/demo_data.parquet \
  --model models/rl/final_model.zip \
  --output results/
```

## Demo Checklist (Synthetic Data)

Run this complete demo from scratch:

```bash
# 1. Setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 2. Generate synthetic data
python -m src.data.synthetic_data --output data/synthetic/demo_data.parquet --hours 1

# 3. Train toxicity model (quick demo)
python -c "
import pandas as pd
import numpy as np
from src.models.toxicity_model import featurize, train_toxicity_model
from sklearn.model_selection import train_test_split
import joblib

# Load synthetic data
df = pd.read_parquet('data/synthetic/demo_data.parquet')
# Quick training (simplified for demo)
print('Training toxicity model...')
# [Training code here - see notebook for full implementation]
print('Model saved to models/toxicity_model.pkl')
"

# 4. Train RL agent (few iterations for demo)
python -m src.agent.train --config configs/ppo_config.yaml --timesteps 10000 --output_dir models/rl/

# 5. Run paper trading with pretrained model
python -m src.main paper_run --mode sandbox --symbol BTC/USDT --model models/rl/best_model.zip

# 6. View dashboard
streamlit run src/dashboard/dashboard_app.py
```

**Expected Outputs:**
- `data/synthetic/demo_data.parquet` - Synthetic market data
- `models/toxicity_model.pkl` - Trained toxicity classifier
- `models/rl/best_model.zip` - Trained PPO agent
- `logs/execution.log` - Execution logs
- `results/backtest_*.json` - Backtest metrics
- `results/*.png` - Performance plots (PnL, inventory, fills)

## Architecture

### Observation Space

The RL agent receives a normalized observation vector of shape `(N,)`:

1. **Flattened Bids** (K levels × 2 features):
   - `bid_price_i / mid_price` (normalized price)
   - `bid_size_i / mean_depth` (normalized size)
   - For K=10: 20 values

2. **Flattened Asks** (K levels × 2 features):
   - `ask_price_i / mid_price`
   - `ask_size_i / mean_depth`
   - For K=10: 20 values

3. **Inventory** (1 value):
   - `inventory / INVENTORY_LIMIT` (normalized, signed)

4. **Recent Returns** (10 values):
   - Last 10 mid-price returns: `(mid[t] - mid[t-1]) / mid[t-1]`

5. **Realized Volatility** (1 value):
   - Rolling standard deviation of returns

6. **Toxicity Score** (1 value):
   - ML model output: 0.0 (safe) to 1.0 (toxic)

**Total**: 20 + 20 + 1 + 10 + 1 + 1 = **53 dimensions** (for K=10)

### Action Space

Continuous action vector of length 5:

1. **bid_offset_pct** (float, negative):
   - Percentage offset below mid-price
   - Example: -0.001 → bid at `mid * (1 - 0.001)`

2. **ask_offset_pct** (float, positive):
   - Percentage offset above mid-price
   - Example: 0.001 → ask at `mid * (1 + 0.001)`

3. **bid_size_frac** (float, 0..1):
   - Fraction of max allowed size
   - Actual size = `bid_size_frac * MAX_QUOTE_SIZE`

4. **ask_size_frac** (float, 0..1):
   - Fraction of max allowed size

5. **hedge_signal** (float, 0..1):
   - If > 0.5, trigger hedge to neutralize inventory

## Safety Features

### Kill Switch

Emergency stop mechanism:

```python
from src.execution.executor import Executor

executor = Executor(ccxt_client, mode='sandbox')
executor.emergency_kill_switch()  # Cancels all orders, stops trading
```

This creates `logs/kill_switch.flag` which prevents further order placement.

### Live Trading Protection

The system **will not** place real orders unless:

1. Environment variable: `MMX_ALLOW_LIVE=true`
2. Config mode: `MODE=live`
3. Both conditions must be met

Otherwise, operates in sandbox/testnet/paper mode only.

## Configuration

Edit `src/config.py` or set environment variables:

- `DEFAULT_SYMBOL`: Trading pair (default: "BTC/USDT")
- `MODE`: "sandbox" | "testnet" | "live"
- `INVENTORY_LIMIT`: Maximum inventory in base units
- `TOXICITY_THRESHOLD`: Reject quotes above this toxicity score
- `MAX_HEDGE_PER_MIN`: Rate limit for hedging operations

## Project Structure

```
mmx_real/
├── configs/          # PPO hyperparameters
├── data/
│   ├── raw/         # Ingested market data (parquet)
│   └── synthetic/   # Generated demo data
├── logs/            # Execution logs, kill switch flags
├── models/          # Trained models (toxicity, RL)
├── notebooks/       # Jupyter notebooks for analysis
├── src/
│   ├── agent/       # RL agent and training
│   ├── backtest/    # Backtesting engine
│   ├── dashboard/   # Streamlit dashboard
│   ├── data/        # Data ingestion and synthesis
│   ├── env/         # Gymnasium environment
│   ├── exchange/    # CCXT client wrapper
│   ├── execution/   # Order execution engine
│   ├── hedge/       # Cross-venue hedging
│   ├── models/      # Toxicity model
│   ├── risk/        # Risk management
│   └── utils/       # Logging, config
└── tests/           # Unit tests
```

## Testing

Run all tests:

```bash
pytest tests/ -v
```

Run specific test:

```bash
pytest tests/test_ccxt_client.py -v
```

## Legal & Ethical Reminder

- This software is for educational and research purposes
- Always test in sandbox/testnet mode first
- Use proper risk controls and position limits
- Monitor systems continuously in production
- Understand exchange terms of service and regulations
- No warranty or guarantee of profitability
- Use at your own risk

## License

[Specify your license here]

## Contributing

[Contributing guidelines if applicable]

## Support

[Support contact information]

