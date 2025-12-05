# Setup Real Data Collection

## Quick Setup Guide

**✅ CURRENT SETUP: Kraken (No API Keys Needed!)**

The system is already configured to use Kraken exchange, which allows public market data access without API keys. You can start collecting real data immediately!

### Option 1: Use Kraken (Current - No Keys Needed) ✅

**Already configured!** Just run:
```bash
./collect_kraken_data.sh
```

### Option 2: Use Other Exchanges (If Needed)

If you want to use a different exchange (like Binance, Coinbase, etc.):

#### Step 1: Get API Keys

For **Binance Testnet**:
1. Visit: https://testnet.binance.vision/
2. Sign up (free)
3. Create API key

For **Other Exchanges**: Follow their respective testnet/sandbox setup

#### Step 2: Configure .env File

Edit the `.env` file:

```bash
# Open .env file
nano .env
# or
code .env
# or any text editor
```

Replace these lines:
```
EXCHANGE_API_KEY=your_testnet_api_key_here
EXCHANGE_SECRET=your_testnet_secret_here
```

With your actual keys:
```
EXCHANGE_API_KEY=abc123xyz789...
EXCHANGE_SECRET=def456uvw012...
```

### Step 3: Collect Real Data

**Current Setup (Kraken - Recommended):**
```bash
# Interactive script
./collect_kraken_data.sh

# Or manually
python -m src.data.ingest \
  --symbol BTC/USDT \
  --out_dir data/raw \
  --max_duration 3600
```

**For Other Exchanges:**
```bash
# Make sure .env is configured for your exchange
python -m src.data.ingest \
  --symbol BTC/USDT \
  --out_dir data/raw \
  --max_duration 3600
```

### Step 4: Verify Data Collection

```bash
# Check collected files
ls -lh data/raw/

# You should see files like:
# BTC_USDT_20241205_14.parquet
# BTC_USDT_20241205_15.parquet
```

### Step 5: Use the Real Data

```bash
# Run backtest with real data
python -m src.backtest.backtest \
  --data data/raw/BTC_USDT_*.parquet \
  --model models/rl/final_model.zip \
  --output results/real_data/

# Or train on real data
python -m src.agent.train \
  --config configs/ppo_config.yaml \
  --timesteps 50000
```

---

## Troubleshooting

### "API key invalid"
- Check that you copied the keys correctly
- Make sure there are no extra spaces
- Verify `EXCHANGE_TESTNET=true` in .env

### "Connection failed"
- Check your internet connection
- Verify testnet is accessible: https://testnet.binance.vision/
- Try again - sometimes testnet has temporary issues

### "No data collected"
- Check that the script is running
- Look at logs in `logs/execution.log`
- Make sure API keys are correct

---

## What Happens During Collection

1. **Connects to Binance Testnet** (no real money)
2. **Fetches orderbook** every second
3. **Fetches recent trades**
4. **Saves to parquet files** (hourly files)
5. **Continues until duration reached** or you stop it

---

## Safety Notes

✅ **Testnet is safe** - Uses fake money, real data
✅ **No real money at risk** - Testnet only
✅ **Can stop anytime** - Press Ctrl+C
✅ **Data is saved automatically** - Even if you stop early

---

**Ready to collect real data!** 🚀

