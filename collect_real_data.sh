#!/bin/bash
# Helper script to collect real market data from testnet

echo "=========================================="
echo "MMX Real - Collect Real Market Data"
echo "=========================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    echo "   Please create .env file first."
    exit 1
fi

# Load environment variables
source .env 2>/dev/null || true

# Check if API keys are set
if [ "$EXCHANGE_API_KEY" = "your_testnet_api_key_here" ] || [ -z "$EXCHANGE_API_KEY" ]; then
    echo "⚠️  API keys not configured!"
    echo ""
    echo "Please edit .env file and add your testnet API keys:"
    echo "  1. Get keys from: https://testnet.binance.vision/"
    echo "  2. Edit .env file"
    echo "  3. Replace 'your_testnet_api_key_here' with your actual key"
    echo ""
    exit 1
fi

echo "✅ API keys configured"
echo "✅ Mode: $MODE"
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
echo "Starting data collection..."
echo "  Symbol: BTC/USDT"
echo "  Duration: $duration seconds ($(($duration / 3600)) hours)"
echo "  Output: data/raw/"
echo ""
echo "Press Ctrl+C to stop early"
echo ""

# Activate venv and run
source venv/bin/activate
python -m src.data.ingest \
    --symbol BTC/USDT \
    --out_dir data/raw \
    --max_duration $duration

echo ""
echo "✅ Data collection complete!"
echo "   Check data/raw/ for collected files"

