import time
import random

print("=" * 40)
print("🤖 BOT SCALPING - SIMULATION")
print("Mode: TEST (pas d'argent réel)")
print("=" * 40)

compte = 100
trades_gagnants = 0
trades_perdants = 0

while True:
    try:
        print(f"💰 Capital: {compte:.2f} USDT")
        
        if random.random() > 0.5:
            profit = compte * 0.004
            compte += profit
            trades_gagnants += 1
            print(f"✅ GAGNÉ +{profit:.2f} USDT")
        else:
            perte = compte * 0.003
            compte -= perte
            trades_perdants += 1
            print(f"❌ PERDU -{perte:.2f} USDT")
        
        print(f"📊 Gagnés: {trades_gagnants} | Perdus: {trades_perdants}")
        print("-" * 30)
        time.sleep(5)
        
    except KeyboardInterrupt:
        print("\n🛑 Bot arrêté")
        break