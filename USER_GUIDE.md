# MMX Real - Complete User Guide

> **Quick Links:** [README.md](README.md) | [QUICK_START.txt](QUICK_START.txt)

## 📖 What Is This Program?

**MMX Real** is a **production-ready cryptocurrency market making system** that uses **Artificial Intelligence** to automatically trade on crypto exchanges.

### What Does It Do?

1. **Monitors Market Data** - Watches real-time prices and order books
2. **Makes Trading Decisions** - Uses AI (Reinforcement Learning) to decide when to buy/sell
3. **Executes Trades** - Automatically places orders on exchanges
4. **Manages Risk** - Protects against losses with safety features
5. **Tracks Performance** - Shows how well it's performing

### Key Features

- 🤖 **AI-Powered Trading** - Uses Reinforcement Learning (PPO algorithm)
- 🛡️ **Risk Management** - Automatic safety limits and circuit breakers
- 📊 **Real-Time Monitoring** - Dashboard to watch performance
- 🔒 **Safe by Default** - Testnet/sandbox mode (no real money unless you enable it)
- 📈 **Backtesting** - Test strategies on historical data
- ⚡ **Fast Execution** - Automated order placement

---

## 🎯 What Problem Does It Solve?

**Market Making** = Providing liquidity by constantly buying and selling

**Traditional Approach:**
- Manual trading
- Rule-based strategies
- Limited adaptability

**MMX Real Approach:**
- AI learns optimal strategies
- Adapts to market conditions
- Automates everything
- Reduces human error

---

## 🚀 Quick Start Guide

### Step 1: Setup (One-Time)

```bash
# Navigate to project
cd mmx_real

# Activate virtual environment
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies (if not already done)
pip install -r requirements.txt
```

### Step 2: Generate Test Data (Optional)

```bash
# Create synthetic market data for testing
python -m src.data.synthetic_data \
  --output data/synthetic/demo_data.parquet \
  --hours 1
```

### Step 3: Train the AI Model (One-Time)

```bash
# Train the AI agent (takes 30-60 minutes)
python -m src.agent.train \
  --config configs/ppo_config.yaml \
  --timesteps 50000 \
  --output_dir models/rl/
```

**Note:** Models are already trained! You can skip this step.

### Step 4: Run the Program

**Option A: Sandbox Mode (Simulated - Recommended for Testing)**
```bash
python -m src.main paper_run \
  --mode sandbox \
  --symbol BTC/USDT \
  --model models/rl/final_model.zip \
  --data data/synthetic/demo_data.parquet
```

**Option B: Testnet Mode (Real Exchange, Fake Money)**
```bash
# First, set up .env file with testnet API keys (if trading)
# For market data collection, Kraken works without keys
python -m src.main paper_run \
  --mode testnet \
  --symbol BTC/USDT \
  --model models/rl/final_model.zip
```

**Option C: Collect Real Market Data**
```bash
# Collect real data from Kraken (no API keys needed)
./collect_kraken_data.sh

# Or manually
python -m src.data.ingest --symbol BTC/USDT --out_dir data/raw --max_duration 3600
```

**Option C: View Dashboard**
```bash
streamlit run src/dashboard/dashboard_app.py
```

---

## 📋 Common Use Cases

### 1. Testing with Synthetic Data

**Best for:** Learning how the system works

```bash
# Generate test data
python -m src.data.synthetic_data --output data/synthetic/test.parquet --hours 1

# Run backtest
python -m src.backtest.backtest \
  --data data/synthetic/test.parquet \
  --model models/rl/final_model.zip \
  --output results/
```

### 2. Paper Trading (Simulated)

**Best for:** Testing strategies without risk

```bash
python -m src.main paper_run \
  --mode sandbox \
  --symbol BTC/USDT \
  --model models/rl/final_model.zip \
  --data data/synthetic/demo_data.parquet
```

### 3. Real Data Testing (Testnet)

**Best for:** Testing with real market conditions (no real money)

```bash
# 1. Get testnet API keys from Binance Testnet
# 2. Add to .env file
# 3. Ingest real data
python -m src.data.ingest --symbol BTC/USDT --out_dir data/raw

# 4. Run paper trading
python -m src.main paper_run --mode testnet --symbol BTC/USDT
```

### 4. Performance Analysis

**Best for:** Understanding how well the AI performs

```bash
# Run backtest
python -m src.backtest.backtest \
  --data data/synthetic/demo_data.parquet \
  --model models/rl/final_model.zip \
  --output results/

# View results
cat results/metrics.json
# Check plots: results/pnl.png, results/inventory.png
```

---

## 🎮 How to Use - Step by Step

### Scenario 1: First Time User

1. **Open Terminal**
   ```bash
   cd mmx_real
   source venv/bin/activate
   ```

2. **Check Everything Works**
   ```bash
   python -c "from src.env.live_env import LiveMMEnv; print('✅ System OK')"
   ```

3. **Run a Quick Test**
   ```bash
   python -m src.backtest.backtest \
     --data data/synthetic/demo_data.parquet \
     --output results/quick_test/ \
     --max_steps 100
   ```

4. **View Results**
   - Check `results/quick_test/metrics.json` for performance
   - View `results/quick_test/pnl.png` for profit chart

### Scenario 2: Running Paper Trading

1. **Start Paper Trading**
   ```bash
   python -m src.main paper_run \
     --mode sandbox \
     --symbol BTC/USDT \
     --model models/rl/final_model.zip \
     --data data/synthetic/demo_data.parquet
   ```

2. **What You'll See**
   - Logs showing trading activity
   - PnL updates
   - Inventory changes
   - Toxicity scores

3. **Stop Trading**
   - Press `Ctrl+C` to stop safely

### Scenario 3: Using Real Data

**Current Setup: Using Kraken (No API Keys Needed)**

1. **Collect Real Market Data**
   ```bash
   # Easy way - interactive script
   ./collect_kraken_data.sh
   
   # Or manually
   python -m src.data.ingest \
     --symbol BTC/USDT \
     --out_dir data/raw \
     --max_duration 3600  # 1 hour
   ```

2. **Use Real Data for Backtesting**
   ```bash
   python -m src.backtest.backtest \
     --data data/raw/BTC_USDT_*.parquet \
     --model models/rl/final_model.zip \
     --output results/real_data/
   ```

3. **Train on Real Data**
   ```bash
   # Update config to use real data
   # Edit configs/ppo_config.yaml: historical_data_path = "data/raw/BTC_USDT_*.parquet"
   python -m src.agent.train \
     --config configs/ppo_config.yaml \
     --timesteps 50000
   ```

**Note**: The system is currently configured to use Kraken, which allows public market data access without API keys. For trading, you would need API keys from an exchange.

---

## 📊 Understanding the Output

### When Running Paper Trading

You'll see logs like:
```
2025-12-05 14:48:35 | INFO | Starting paper trading in sandbox mode
2025-12-05 14:48:36 | INFO | Step 0: PnL=$0.00, Inventory=0.0000, Toxicity=0.5000
2025-12-05 14:48:37 | INFO | Step 100: PnL=$22.51, Inventory=0.1000, Toxicity=0.4500
```

**What This Means:**
- **PnL** = Profit and Loss (how much money made/lost)
- **Inventory** = Current position (positive = long, negative = short)
- **Toxicity** = Risk score (0 = safe, 1 = dangerous)

### Backtest Results

After running a backtest, check `results/metrics.json`:
```json
{
  "final_pnl": 22.51,
  "max_pnl": 22.51,
  "total_trades": 290,
  "sharpe_ratio": 0.18
}
```

**Key Metrics:**
- **final_pnl**: Total profit/loss
- **total_trades**: Number of trades executed
- **sharpe_ratio**: Risk-adjusted return (higher is better)

---

## 🎛️ Main Commands Reference

### Data Management
```bash
# Generate synthetic data
python -m src.data.synthetic_data --output data/synthetic/demo.parquet --hours 1

# Ingest real data (requires API keys)
python -m src.data.ingest --symbol BTC/USDT --out_dir data/raw
```

### Training
```bash
# Train toxicity model (use notebook)
jupyter notebook notebooks/train_toxicity.ipynb

# Train RL agent
python -m src.agent.train --config configs/ppo_config.yaml --timesteps 50000
```

### Trading
```bash
# Paper trading (sandbox)
python -m src.main paper_run --mode sandbox --symbol BTC/USDT --model models/rl/final_model.zip

# Paper trading (testnet)
python -m src.main paper_run --mode testnet --symbol BTC/USDT --model models/rl/final_model.zip
```

### Analysis
```bash
# Run backtest
python -m src.backtest.backtest --data data/synthetic/demo_data.parquet --model models/rl/final_model.zip

# View dashboard
streamlit run src/dashboard/dashboard_app.py
```

---

## 🔧 Configuration

### Environment Variables (.env file)

```bash
# Exchange API (for real data)
EXCHANGE_API_KEY=your_key
EXCHANGE_SECRET=your_secret
EXCHANGE_TESTNET=true  # Use testnet (safe)

# Trading mode
MODE=sandbox  # sandbox, testnet, or live
MMX_ALLOW_LIVE=false  # NEVER set true without testing!

# Exchange name
EXCHANGE_NAME=binance
```

### PPO Config (configs/ppo_config.yaml)

Key settings:
- `learning_rate`: How fast AI learns (default: 3e-4)
- `total_timesteps`: Training duration (default: 200000)
- `inventory_limit`: Max position size (default: 10.0)

---

## ⚠️ Important Safety Notes

### ⛔ NEVER Do This:
- ❌ Enable live trading without testing
- ❌ Use real API keys in test mode
- ❌ Trade with money you can't afford to lose
- ❌ Skip testing in sandbox first

### ✅ Always Do This:
- ✅ Test in sandbox mode first
- ✅ Use testnet for real data testing
- ✅ Monitor performance continuously
- ✅ Use kill switch if something goes wrong
- ✅ Start with small position sizes

### Emergency Stop

If something goes wrong:
```python
# In Python console
from src.execution.executor import Executor
executor.emergency_kill_switch()  # Stops all trading immediately
```

Or manually:
```bash
# Create kill switch flag
echo '{"active": true}' > logs/kill_switch.flag
```

---

## 📈 Performance Tips

### For Better Results:

1. **Train Longer**
   - More timesteps = better performance
   - Recommended: 100k+ timesteps

2. **Use Real Data**
   - Train on actual market data
   - Better generalization

3. **Tune Hyperparameters**
   - Adjust learning rate
   - Modify reward function
   - Test different configurations

4. **Monitor Closely**
   - Watch dashboard
   - Check logs regularly
   - Review performance metrics

---

## 🐛 Troubleshooting

### Problem: "Module not found"
**Solution:**
```bash
pip install -r requirements.txt
```

### Problem: "Model file not found"
**Solution:**
```bash
# Train the model first
python -m src.agent.train --config configs/ppo_config.yaml --timesteps 10000
```

### Problem: "No data found"
**Solution:**
```bash
# Generate synthetic data
python -m src.data.synthetic_data --output data/synthetic/demo_data.parquet
```

### Problem: "API key invalid"
**Solution:**
- Check `.env` file
- Verify API keys are correct
- For testnet, ensure `EXCHANGE_TESTNET=true`

### Problem: Program runs slowly
**Solution:**
- This is normal for AI training
- Use fewer timesteps for testing
- Training takes 30-60 minutes typically

---

## 📚 Additional Resources

- **README.md** - Architecture and technical details
- **QUICK_START.txt** - Quick setup guide

## 🔄 Using Real Data

**✅ Currently Configured: Kraken (No API Keys Needed!)**

The system is set up to collect real market data from Kraken exchange. No API keys are required for market data collection.

### Collect Real Data
```bash
# Easy way - interactive script
./collect_kraken_data.sh

# Or manually
python -m src.data.ingest --symbol BTC/USDT --out_dir data/raw --max_duration 3600
```

### Use Real Data
```bash
# Backtest with real data
python -m src.backtest.backtest \
  --data data/raw/BTC_USDT_*.parquet \
  --model models/rl/final_model.zip \
  --output results/

# Train on real data
python -m src.agent.train \
  --config configs/ppo_config.yaml \
  --timesteps 50000
```

### Switch to Other Exchanges
To use other exchanges (like Binance, Coinbase, etc.), edit `.env`:
```
EXCHANGE_NAME=binance  # or coinbase, okx, bybit, etc.
EXCHANGE_API_KEY=your_key  # if needed
EXCHANGE_SECRET=your_secret  # if needed
```

## 📊 Data Types

The system uses two types of market data:

1. **Orderbook Snapshots** - Current buy/sell orders (bids and asks)
2. **Trades** - Historical executed trades (price, size, side)

**Current setup**: The system is configured to use **Kraken exchange** for real market data collection. No API keys are needed for market data access. Real data files are stored in `data/raw/` as parquet files. Synthetic data is also available in `data/synthetic/demo_data.parquet` for testing.

---

## 🎤 Quick Presentation Tips

**What to say:**
- "AI-powered cryptocurrency market making system using Reinforcement Learning"
- "Production-ready with safety features (testnet mode, kill switch, circuit breakers)"
- "Three modes: Sandbox (simulated), Testnet (real exchange, fake money), Live (real trading)"
- "Key features: AI learning, risk management, real-time monitoring, backtesting"

**Quick demo:**
```bash
# Run backtest
python -m src.backtest.backtest --data data/synthetic/demo_data.parquet --model models/rl/final_model.zip

# Launch dashboard
streamlit run src/dashboard/dashboard_app.py
```

---

**Ready to use!** 🎉

