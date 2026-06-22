import time
import sqlite3
import requests
from datetime import datetime, timedelta
from binance.client import Client
from binance.enums import *
from dotenv import load_dotenv
import os

# Couleurs
VERT = '\033[92m'
ROUGE = '\033[91m'
JAUNE = '\033[93m'
CYAN = '\033[96m'
BLANC = '\033[97m'
GRAS = '\033[1m'
FIN = '\033[0m'

# Clés
load_dotenv()
client = Client(os.getenv("BINANCE_API_KEY"), os.getenv("BINANCE_API_SECRET"))
client.API_URL = 'https://testnet.binance.vision/api'
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Base de données
conn = sqlite3.connect('data/trades.db')
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT, symbol TEXT, entry REAL, exit REAL,
    pnl REAL, pnl_pct REAL, result TEXT)''')
c.execute('''CREATE TABLE IF NOT EXISTS daily_params (
    date TEXT PRIMARY KEY, tp REAL, sl REAL,
    pos_size REAL, win_rate REAL, trades_total INTEGER)''')
conn.commit()

# Paramètres
TP_PCT = 0.005
SL_PCT = 0.003
POS_USDT = 20
TRAILING_START = 0.004
TRAILING_STEP = 0.002
MAX_LOSS_PCT = 0.05

SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT']
positions = {}
total_trades = 0
wins = 0
losses = 0
pnl_total = 0.0
loss_today = 0.0
last_day = datetime.now().day
learned = False

def tg(msg):
    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                      data={"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=5)
    except: pass

def px(s):
    try: return float(client.get_symbol_ticker(symbol=s)['price'])
    except: return 0.0

def bal(a='USDT'):
    try: return float(client.get_asset_balance(asset=a)['free'])
    except: return 0.0

def signal(sym):
    try:
        kl = client.get_klines(symbol=sym, interval=KLINE_INTERVAL_1MINUTE, limit=30)
        if len(kl) < 30: return False, 0.0
        cl = [float(k[4]) for k in kl]
        vl = [float(k[5]) for k in kl]
        ma20 = sum(cl[-21:-1]) / 20
        cp = cl[-1]
        if cp > ma20 * 0.998 and cl[-1] > cl[-2] and vl[-1] > sum(vl[-11:-1]) / 10 * 0.8:
            return True, cp
        return False, cp
    except: return False, 0.0

def buy(sym):
    s, ep = signal(sym)
    if not s or bal() < POS_USDT: return
    q = POS_USDT / ep
    if 'BTC' in sym: q = round(q, 5)
    elif 'ETH' in sym: q = round(q, 4)
    else: q = round(q, 1)
    if q <= 0: return
    try:
        o = client.order_market_buy(symbol=sym, quantity=q)
        if o['status'] == 'FILLED':
            positions[sym] = {'entry': ep, 'qty': q, 'tp': ep*(1+TP_PCT),
                              'sl': ep*(1-SL_PCT), 'highest': ep}
            print(f"{VERT}✅ ACHAT {sym} @ {ep:.4f} x{q}{FIN}")
            tg(f"🟢 <b>ACHAT</b>\n📊 {sym}\n💵 ${ep:.2f}\n🎯 TP: ${ep*(1+TP_PCT):.2f}\n🛑 SL: ${ep*(1-SL_PCT):.2f}")
    except Exception as e:
        print(f"{ROUGE}❌ Achat {sym}: {e}{FIN}")

def check():
    global total_trades, wins, losses, pnl_total, loss_today
    for sym in list(positions.keys()):
        p = positions[sym]
        cp = px(sym)
        if cp == 0: continue
        if cp > p['highest']: p['highest'] = cp
        profit = (cp - p['entry']) / p['entry']
        if profit >= TRAILING_START:
            p['sl'] = max(p['sl'], p['entry'] * 1.0001)
        if profit >= TRAILING_START + TRAILING_STEP:
            p['sl'] = max(p['sl'], p['highest'] * (1 - TRAILING_STEP))
        reason = None
        if cp >= p['tp']: reason = 'TP'
        elif cp <= p['sl']: reason = 'SL'
        if reason:
            try:
                o = client.order_market_sell(symbol=sym, quantity=p['qty'])
                if o['status'] == 'FILLED':
                    pnl = (cp - p['entry']) * p['qty']
                    pnl_pct = profit * 100
                    total_trades += 1
                    pnl_total += pnl
                    if pnl > 0:
                        wins += 1
                        print(f"{VERT}🎯 {reason} {sym} +{pnl:.2f} USDT (+{pnl_pct:.2f}%){FIN}")
                        tg(f"🎯 <b>{reason}</b>\n📊 {sym}\n💰 +{pnl:.2f} USDT (+{pnl_pct:.2f}%)")
                    else:
                        losses += 1
                        loss_today += abs(pnl)
                        print(f"{ROUGE}🛑 {reason} {sym} {pnl:.2f} USDT ({pnl_pct:.2f}%){FIN}")
                        tg(f"🛑 <b>{reason}</b>\n📊 {sym}\n💰 {pnl:.2f} USDT ({pnl_pct:.2f}%)")
                    c.execute("INSERT INTO trades (date,symbol,entry,exit,pnl,pnl_pct,result) VALUES (?,?,?,?,?,?,?)",
                              (datetime.now().isoformat(), sym, p['entry'], cp, pnl, pnl_pct, reason))
                    conn.commit()
                    del positions[sym]
            except Exception as e:
                print(f"{ROUGE}❌ Vente {sym}: {e}{FIN}")
                try:
                    a = sym.replace('USDT', '')
                    qf = bal(a)
                    if qf > 0:
                        client.order_market_sell(symbol=sym, quantity=round(qf, 5 if 'BTC' in sym else 4 if 'ETH' in sym else 1))
                except: pass
                if sym in positions: del positions[sym]

def learn():
    global TP_PCT, SL_PCT, learned
    if learned: return
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    c.execute("SELECT pnl_pct FROM trades WHERE date LIKE ?", (yesterday + '%',))
    trades = c.fetchall()
    if len(trades) < 5:
        print(f"{CYAN}🧠 Pas assez de trades ({len(trades)}){FIN}")
        learned = True
        return
    wins_list = [abs(t[0]) for t in trades if t[0] > 0]
    loss_list = [abs(t[0]) for t in trades if t[0] <= 0]
    if not wins_list or not loss_list: learned = True; return
    avg_win = sum(wins_list) / len(wins_list)
    avg_loss = sum(loss_list) / len(loss_list)
    win_rate = len(wins_list) / len(trades) * 100
    old_tp = TP_PCT
    old_sl = SL_PCT
    if avg_win > TP_PCT * 100 * 1.3: TP_PCT = round(TP_PCT * 1.05, 4)
    elif avg_win < TP_PCT * 100 * 0.5: TP_PCT = round(TP_PCT * 0.95, 4)
    if avg_loss > SL_PCT * 100 * 1.5: SL_PCT = round(SL_PCT * 0.9, 4)
    elif avg_loss < SL_PCT * 100 * 0.3: SL_PCT = round(SL_PCT * 1.02, 4)
    TP_PCT = max(0.003, min(0.01, TP_PCT))
    SL_PCT = max(0.001, min(0.005, SL_PCT))
    c.execute("INSERT OR REPLACE INTO daily_params VALUES (?,?,?,?,?,?)",
              (yesterday, TP_PCT, SL_PCT, POS_USDT, win_rate, len(trades)))
    conn.commit()
    print(f"{CYAN}🧠 APPRIS: TP {old_tp*100:.2f}→{TP_PCT*100:.2f}% SL {old_sl*100:.2f}→{SL_PCT*100:.2f}% Win:{win_rate:.0f}%{FIN}")
    tg(f"🧠 <b>APPRENTISSAGE</b>\n📊 {len(trades)} trades | Win: {win_rate:.0f}%\nTP: {old_tp*100:.2f}→{TP_PCT*100:.2f}%\nSL: {old_sl*100:.2f}→{SL_PCT*100:.2f}%")
    learned = True

def reset_day():
    global loss_today, last_day, learned
    d = datetime.now().day
    if d != last_day:
        if last_day != 0: learn()
        loss_today = 0.0
        last_day = d
        learned = False

def dashboard():
    usdt = bal()
    wr = (wins/total_trades*100) if total_trades > 0 else 0
    pc = VERT if pnl_total >= 0 else ROUGE
    print(f"{CYAN}╔══════════════════════════════════════╗{FIN}")
    print(f"{CYAN}║  🤖 BOT LIVE3 | {datetime.now().strftime('%H:%M:%S')}          ║{FIN}")
    print(f"{CYAN}║  💰 USDT: {GRAS}{usdt:.2f}{FIN} | Pos: {len(positions)}              ║{FIN}")
    print(f"{CYAN}║  📈 {total_trades} trades | {VERT}✅{wins}{FIN} {ROUGE}❌{losses}{FIN} | Win: {wr:.0f}%          ║{FIN}")
    print(f"{CYAN}║  💵 PnL: {pc}{pnl_total:+.2f}{FIN} USDT                     ║{FIN}")
    print(f"{CYAN}║  ⚙️  TP:{TP_PCT*100:.1f}% SL:{SL_PCT*100:.1f}% | {POS_USDT}$/trade     ║{FIN}")
    print(f"{CYAN}║  📈 Trail: {TRAILING_START*100:.1f}%→BE {TRAILING_STEP*100:.1f}% step    ║{FIN}")
    print(f"{CYAN}╚══════════════════════════════════════╝{FIN}")

print(f"{VERT}🚀 BOT LIVE3 DÉMARRÉ{FIN}\n")
tg(f"🚀 <b>BOT LIVE3 DÉMARRÉ</b>\n💰 Solde: ${bal():.2f}\n⚙️ TP:{TP_PCT*100:.1f}% SL:{SL_PCT*100:.1f}% | 20$/trade")

while True:
    try:
        reset_day()
        check()
        dashboard()
        if loss_today < bal() * MAX_LOSS_PCT:
            for sym in SYMBOLS:
                if sym not in positions:
                    buy(sym)
                    time.sleep(2)
        else:
            print(f"{JAUNE}🚨 Circuit breaker{FIN}")
            tg("🚨 <b>CIRCUIT BREAKER</b>")
            time.sleep(300)
        time.sleep(10)
    except KeyboardInterrupt:
        print(f"\n{JAUNE}🛑 Arrêt | PnL: {pnl_total:+.2f}{FIN}")
        tg(f"🛑 <b>ARRÊT</b>\n💰 PnL: ${pnl_total:+.2f}\n📈 {total_trades} trades")
        conn.close()
        break
    except Exception as e:
        print(f"{ROUGE}Erreur: {e}{FIN}")
        time.sleep(15)