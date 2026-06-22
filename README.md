# 🤖 Bot Scalping - Binance Testnet

Bot de trading algorithmique 24/7 pour Binance Spot Testnet.

## 📊 Stratégie
- **Signal** : Tendance (MA20) + Momentum + Volume
- **Take Profit** : +0.5%
- **Stop Loss** : -0.3%
- **Trailing Stop** : Activé à +0.4%, suit à -0.2% du plus haut
- **Capital/trade** : 20 USDT
- **Circuit breaker** : -5% du capital

## 🧠 Auto-apprentissage
Chaque jour, le bot analyse ses trades et ajuste TP/SL automatiquement.

## 📱 Notifications
Alertes Telegram en temps réel (achats, ventes, apprentissage).

## ⚙️ Installation
```bash
pip install -r requirements.txt
python bot_live3.py