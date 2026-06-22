from binance.client import Client
from dotenv import load_dotenv
import os

load_dotenv()
c = Client(os.getenv('BINANCE_API_KEY'), os.getenv('BINANCE_API_SECRET'))
c.API_URL = 'https://testnet.binance.vision/api'

balances = c.get_account()['balances']
for b in balances:
    free = float(b['free'])
    if free > 0:
        print(f"{b['asset']}: {free}")