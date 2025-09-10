import os
import sys
from ib_insync import *

"""
IBKR Data Connection Test:
- Connects to TWS/IB Gateway
- Streams live market data
- Fetches historical bars
- Tests data pipeline without trading
"""

# Connection settings
IB_HOST     = os.getenv("IB_HOST", "127.0.0.1")   # If Gateway/TWS runs on host & you're in Docker on Mac/Win, prefer host.docker.internal
IB_PORT     = int(os.getenv("IB_PORT", "7497"))   # Paper: 7497, Live: 7496 (default)
IB_CLIENTID = int(os.getenv("IB_CLIENT_ID", "1"))

# Contract settings (US stock example)
SYMBOL   = os.getenv("SYMBOL", "AAPL")
EXCHANGE = os.getenv("EXCHANGE", "SMART")
CURRENCY = os.getenv("CURRENCY", "USD")
PRIMARY  = os.getenv("PRIMARY_EXCHANGE", "NASDAQ")  # Helps with routing

# Historical data settings
DURATION    = os.getenv("HIST_DURATION", "1 D")        # e.g. 1 D, 1 W, 1 M
BAR_SIZE    = os.getenv("HIST_BAR_SIZE", "5 mins")     # e.g. 1 min, 5 mins, 1 hour, 1 day
WHAT_TO_SHOW= os.getenv("HIST_WHAT", "TRADES")         # TRADES, MIDPOINT, BID, ASK
USE_RTH     = os.getenv("HIST_USE_RTH", "1") == "1"    # 1 = Regular Trading Hours
MARKET_DATA_TYPE = int(os.getenv("MARKET_DATA_TYPE", "1"))
# 1 = live; 2 = frozen; 3 = delayed; 4 = delayed-frozen

def main():
    ib = IB()

    # Enhanced error logging
    def on_error(reqId, code, msg, misc):
        print(f"[IB-ERROR] reqId={reqId} code={code} msg={msg} misc={misc}", file=sys.stderr)
    ib.errorEvent += on_error

    print(f"Connecting to {IB_HOST}:{IB_PORT} (clientId={IB_CLIENTID}) ...")
    try:
        ib.connect(IB_HOST, IB_PORT, clientId=IB_CLIENTID, timeout=10)
        print("✓ Successfully connected to IBKR")
    except Exception as e:
        print(f"✗ Connection failed: {e}")
        return

    # Define contract
    contract = Stock(SYMBOL, EXCHANGE, CURRENCY, primaryExchange=PRIMARY)
    print(f"Contract: {SYMBOL} on {EXCHANGE} ({CURRENCY})")

    # Set market data type
    ib.reqMarketDataType(MARKET_DATA_TYPE)
    print(f"Market data type: {MARKET_DATA_TYPE} ({'Live' if MARKET_DATA_TYPE == 1 else 'Delayed' if MARKET_DATA_TYPE == 3 else 'Delayed-Frozen' if MARKET_DATA_TYPE == 4 else 'Other'})")

    # --- Live market data streaming ---
    print(f"\n{'='*50}")
    print(f"LIVE MARKET DATA STREAM")
    print(f"{'='*50}")
    print(f"Subscribing to live data for {SYMBOL}...")
    
    ticker = ib.reqMktData(contract, genericTickList="", snapshot=False, regulatorySnapshot=False)
    
    # Let the stream populate
    ib.sleep(2.0)
    print(f"\nInitial snapshot:")
    print(f"  Last: ${ticker.last if ticker.last else 'N/A'}")
    print(f"  Bid:  ${ticker.bid if ticker.bid else 'N/A'}")
    print(f"  Ask:  ${ticker.ask if ticker.ask else 'N/A'}")
    print(f"  Close: ${ticker.close if ticker.close else 'N/A'}")
    
    # Stream live updates
    print(f"\nLive updates (3 ticks):")
    for i in range(3):
        ib.sleep(1.0)
        print(f"  Tick {i+1}: Last=${ticker.last if ticker.last else 'N/A'} | Bid=${ticker.bid if ticker.bid else 'N/A'} | Ask=${ticker.ask if ticker.ask else 'N/A'}")

    # --- Historical data ---
    print(f"\n{'='*50}")
    print(f"HISTORICAL DATA")
    print(f"{'='*50}")
    print(f"Requesting: {DURATION} of {BAR_SIZE} bars ({WHAT_TO_SHOW})")
    
    bars = ib.reqHistoricalData(
        contract,
        endDateTime='',
        durationStr=DURATION,
        barSizeSetting=BAR_SIZE,
        whatToShow=WHAT_TO_SHOW,
        useRTH=USE_RTH,
        formatDate=1,
        keepUpToDate=False
    )
    
    if not bars:
        print("✗ No historical bars returned (check permissions/params)")
    else:
        df = util.df(bars)
        print(f"✓ Retrieved {len(bars)} historical bars")
        print(f"\nLast 5 bars:")
        print(df.tail(5).to_string(index=False))
        
        # Basic statistics
        if len(df) > 0:
            print(f"\nSummary statistics:")
            print(f"  Period: {df['date'].iloc[0]} to {df['date'].iloc[-1]}")
            print(f"  High: ${df['high'].max():.2f}")
            print(f"  Low:  ${df['low'].min():.2f}")
            print(f"  Close: ${df['close'].iloc[-1]:.2f}")

    # Clean up
    print(f"\n{'='*50}")
    print("CLEANUP")
    print(f"{'='*50}")
    ib.sleep(0.5)
    ib.disconnect()
    print("✓ Disconnected from IBKR")
    print("\nData connection test completed successfully!")

if __name__ == "__main__":
    main()

 