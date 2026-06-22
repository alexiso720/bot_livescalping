import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # API (Testnet)
    API_KEY = os.getenv("BINANCE_API_KEY")
    API_SECRET = os.getenv("BINANCE_API_SECRET")
    TESTNET = True  # Passer à False pour le live
    
    # Capital
    INITIAL_CAPITAL = 100  # USDT (virtuel testnet)
    
    # Trading
    SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
    MAX_SIMULTANEOUS_TRADES = 1
    POSITION_SIZE_PCT = 0.20  # 20% du capital par trade (ajustable)
    
    # Stratégie scalping
    ATR_PERIOD = 14
    ATR_MULTIPLIER = 1.5  # Seuil de cassure
    VOLUME_SPIKE_THRESHOLD = 1.3  # 30% au-dessus de la moyenne
    
    # Risque
    TAKE_PROFIT_PCT = 0.004   # 0.4%
    STOP_LOSS_PCT = 0.003     # 0.3%
    TRAILING_STOP_PCT = 0.002 # 0.2%
    MAX_DAILY_LOSS_PCT = 0.05 # 5% du capital, circuit breaker
    MAX_CONSECUTIVE_LOSSES = 3
    
    # Auto-optimisation
    OPTIMIZE_DAILY_AT_HOUR = 0  # UTC
    
    # Logs
    LOG_FILE = "logs/bot.log"
