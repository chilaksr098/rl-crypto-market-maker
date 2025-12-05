#!/bin/bash
# Collect real market data from Kraken (no API keys needed)

echo "=========================================="
echo "MMX Real - Collect Real Data from Kraken"
echo "=========================================="
echo ""

# Set environment variables for Kraken
export EXCHANGE_NAME=kraken
export EXCHANGE_API_KEY=""
export EXCHANGE_SECRET=""
export EXCHANGE_TESTNET=false
export MODE=sandbox
export MMX_ALLOW_LIVE=false

echo "✅ Using Kraken (no API keys needed)"
echo "✅ Mode: sandbox"
echo ""

# Ask for duration
echo "How long to collect data?"
echo "  1) 1 hour (3600 seconds)"
echo "  2) 6 hours (21600 seconds)"
echo "  3) 24 hours (86400 seconds)"
echo "  4) Custom duration"
read -p "Enter choice [1-4]: " choice

case $choice in
    1)
        duration=3600
        ;;
    2)
        duration=21600
        ;;
    3)
        duration=86400
        ;;
    4)
        read -p "Enter duration in seconds: " duration
        ;;
    *)
        echo "Invalid choice, using 1 hour"
        duration=3600
        ;;
esac

echo ""
echo "Starting data collection from Kraken..."
echo "  Symbol: BTC/USDT"
echo "  Duration: $duration seconds ($(($duration / 3600)) hours)"
echo "  Output: data/raw/"
echo ""
echo "Press Ctrl+C to stop early"
echo ""

# Activate venv and run
cd "$(dirname "$0")"
source venv/bin/activate
python -m src.data.ingest \
    --symbol BTC/USDT \
    --out_dir data/raw \
    --max_duration $duration

echo ""
echo "✅ Data collection complete!"
echo "   Check data/raw/ for collected files"

