import time
import logging
from datetime import datetime
from config import Config
from exchange.binance_client import BinanceHandler
from strategy.scalping import ScalpingStrategy
from risk.manager import RiskManager
from learner.optimizer import Learner

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def main():
    logger.info("🤖 Démarrage du bot scalping...")
    
    # Initialisation
    exchange = BinanceHandler(Config.API_KEY, Config.API_SECRET, Config.TESTNET)
    strategy = ScalpingStrategy(Config)
    learner = Learner('data/trades.db', Config)
    risk_manager = RiskManager(Config, learner.conn.cursor())
    
    positions = {}  # {symbol: {'entry_price': X, 'quantity': Y, 'tp': Z, 'sl': W}}
    
    logger.info("✅ Bot initialisé. Surveillance des marchés...")
    
    while True:
        try:
            risk_manager.reset_daily_if_needed()
            
            if risk_manager.circuit_breaker:
                logger.warning("🚨 Circuit breaker activé. Pause 1h.")
                time.sleep(3600)
                continue
            
            balance = exchange.get_account_balance('USDT')
            
            for symbol in Config.SYMBOLS:
                if symbol in positions:
                    # Gestion position existante
                    pos = positions[symbol]
                    df = exchange.get_klines(symbol, '1m', limit=5)
                    current_price = float(df['close'].iloc[-1])
                    
                    # Vérifier TP/SL
                    if current_price >= pos['tp']:
                        logger.info(f"🎯 TAKE PROFIT {symbol} à {current_price}")
                        exchange.place_market_sell(symbol, pos['quantity'])
                        pnl = (current_price - pos['entry_price']) * pos['quantity']
                        risk_manager.record_trade_result(pnl)
                        learner.log_trade(symbol, 'BUY', pos['entry_price'], current_price, pnl, (pnl/pos['entry_price'])*100, 0, 0, {})
                        del positions[symbol]
                    elif current_price <= pos['sl']:
                        logger.info(f"🛑 STOP LOSS {symbol} à {current_price}")
                        exchange.place_market_sell(symbol, pos['quantity'])
                        pnl = (current_price - pos['entry_price']) * pos['quantity']
                        risk_manager.record_trade_result(pnl)
                        learner.log_trade(symbol, 'BUY', pos['entry_price'], current_price, pnl, (pnl/pos['entry_price'])*100, 0, 0, {})
                        del positions[symbol]
                else:
                    # Chercher signal
                    if len(positions) >= Config.MAX_SIMULTANEOUS_TRADES:
                        continue
                    
                    df = exchange.get_klines(symbol, '1m', limit=100)
                    signal = strategy.detect_signal(df)
                    
                    if signal == 'BUY' and balance > 10:
                        current_price = float(df['close'].iloc[-1])
                        quantity = risk_manager.calculate_position_size(balance, current_price)
                        if quantity > 0:
                            logger.info(f"📈 SIGNAL BUY {symbol} - Quantité: {quantity}")
                            # En testnet, on simule l'entrée
                            tp, sl = risk_manager.calculate_dynamic_tp_sl(current_price, 'BUY')
                            positions[symbol] = {
                                'entry_price': current_price,
                                'quantity': quantity,
                                'tp': tp,
                                'sl': sl
                            }
                            # exchange.place_market_buy(symbol, quantity)  # Décommenter pour live
            
            # Auto-optimisation quotidienne
            if datetime.utcnow().hour == Config.OPTIMIZE_DAILY_AT_HOUR:
                optimization = learner.analyze_and_optimize()
                if optimization:
                    logger.info(f"📊 Optimisation quotidienne: {optimization}")
            
            time.sleep(15)  # Check toutes les 15 secondes
            
        except Exception as e:
            logger.error(f"❌ Erreur: {e}")
            time.sleep(30)

if __name__ == "__main__":
    main()
