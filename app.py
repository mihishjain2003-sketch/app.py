# app.py
import streamlit as st
import pandas as pd
import sys
import subprocess
from datetime import datetime

# Try to import yfinance, attempt to install if missing
HAS_YFINANCE = True
try:
    import yfinance as yf
except ModuleNotFoundError:
    HAS_YFINANCE = False
    # Attempt to install automatically (works for local/dev; may not work on some hosts)
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "yfinance"])
        import yfinance as yf  # try import again
        HAS_YFINANCE = True
    except Exception:
        HAS_YFINANCE = False

# --- Page config
st.set_page_config(page_title="Nifty & Sensex Live Dashboard", layout="wide")
st.title("📊 Nifty 50 & Sensex — Live Dashboard")

if not HAS_YFINANCE:
    st.error(
        "The Python package `yfinance` is not available in this environment.\n\n"
        "**How to fix:**\n"
        "1. If you're running locally: open a terminal and run:\n"
        "   `pip install yfinance`\n\n"
        "2. If you're deploying to Streamlit Cloud or another host: add `yfinance` to your `requirements.txt` file (example below) and redeploy.\n\n"
        "Example `requirements.txt` entry:\n"
        "```\n"
        "streamlit\n"
        "yfinance\n"
        "pandas\n"
        "```\n\n"
        "After installing/redeploying, re-run the app. The app will continue in demo mode below."
    )

# --- Minimal demo fallback (if yfinance not available)
def demo_data():
    idx = pd.date_range(end=datetime.now(), periods=5, freq="D")
    data = pd.DataFrame({
        "Close": [10000, 10050, 10020, 10080, 10100]
    }, index=idx)
    return data

# --- Settings
INDEXES = {
    "Nifty 50": "^NSEI",
    "Sensex": "^BSESN"
}

# --- Helper: download index data (cached)
@st.cache_data(ttl=60)
def get_index_history(ticker, period="6mo", interval="1d"):
    """
    Returns history DataFrame from yfinance if available.
    If yfinance isn't available, returns a small demo DataFrame.
    """
    if not HAS_YFINANCE:
        return demo_data()
    t = yf.Ticker(ticker)
    hist = t.history(period=period, interval=interval)
    # sometimes yfinance returns tz-aware index; normalize it
    try:
        hist.index = hist.index.tz_localize(None)
    except Exception:
        pass
    return hist

# --- Show index cards
cols = st.columns(len(INDEXES))
for col, (name, ticker) in zip(cols, INDEXES.items()):
    with col:
        data = get_index_history(ticker, period="5d", interval="1d")
        if not data.empty:
            last = data['Close'].iloc[-1]
            prev = data['Close'].iloc[-2] if len(data) > 1 else last
            change = last - prev
            pct = (change / prev) * 100 if prev != 0 else 0
            st.metric(label=f"{name} ({ticker})", value=f"{last:,.2f}", delta=f"{pct:.2f}%")
        else:
            st.write(f"No data for {ticker}")

# --- Choose index to plot
st.markdown("---")
selected_index = st.selectbox("Select index to view history", list(INDEXES.keys()), index=0)
period = st.selectbox("Period", ["1mo", "3mo", "6mo", "1y", "2y"], index=2)
interval = st.selectbox("Interval", ["1d", "1wk", "1mo"], index=0)

hist = get_index_history(INDEXES[selected_index], period=period, interval=interval)
if hist is not None and "Close" in hist.columns and not hist['Close'].empty:
    st.line_chart(hist['Close'])
else:
    st.info("No historical close data available (running in demo mode).")

# --- Constituents: example approach
st.markdown("---")
st.header("Nifty 50 Constituents (example)")

nifty_example = [
    "RELIANCE.NS","HDFCBANK.NS","ICICIBANK.NS","TCS.NS","INFY.NS","KOTAKBANK.NS",
    "HINDUNILVR.NS","SBIN.NS","LT.NS","AXISBANK.NS"
]

@st.cache_data(ttl=60)
def fetch_quotes(ticker_list):
    if not HAS_YFINANCE:
        # return demo last prices
        return pd.Series([101.0 + i for i in range(len(ticker_list))], index=ticker_list)
    df = yf.download(ticker_list, period="1d", interval="1m", progress=False)
    if isinstance(df.columns, pd.MultiIndex) and 'Close' in df.columns:
        closes = df['Close'].iloc[-1]
    elif 'Close' in df.columns:
        closes = df['Close']
    else:
        # fallback: try Ticker.history individually
        closes = {}
        for t in ticker_list:
            tk = yf.Ticker(t)
            h = tk.history(period="1d", interval="1m")
            closes[t] = h['Close'].iloc[-1] if not h.empty else None
        closes = pd.Series(closes)
    return closes

demo_list = nifty_example[:10]
with st.spinner("Fetching latest prices..."):
    closes = fetch_quotes(demo_list)

prices_df = pd.DataFrame({
    "Ticker": list(closes.index),
    "Last Close": [f"{v:,.2f}" if pd.notnull(v) else "N/A" for v in closes.values]
})
st.dataframe(prices_df, use_container_width=True)

st.markdown("*Note:* This dashboard uses Yahoo Finance (via `yfinance`). For production or truly real-time quotes use an official broker/data API (Kite/Upstox/TrueData).")
