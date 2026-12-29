import streamlit as st
import pandas as pd

# --- CONFIGURATION ---
DATA_FILE = 'alldata_ALL_FIELDS.csv'


# Use st.cache_data to load the data only ONCE


@st.cache_data
def load_data():
    try:
        info_db = pd.read_csv(DATA_FILE).set_index('Stock')
        fin_db = pd.read_csv(FINANCIALS_FILE)
        bal_db = pd.read_csv(BALANCE_SHEET_FILE)
        return info_db, fin_db, bal_db
    except FileNotFoundError:
        return None, None, None


# --- LOAD DATA ---
info_db, fin_db, bal_db = load_data()

if info_db is None:
    st.error(f"Could not find data files. Please run your download script.")
    st.stop()

# --- APP LAYOUT ---
st.set_page_config(layout="wide")
st.title("My Personal Stock Screener 📈")

# --- 1. The Search Bar ---
# Get a list of all tickers from the database
ticker_list = info_db.index.unique().tolist()
ticker_symbol = st.selectbox("Select a Stock:", options=ticker_list)

if ticker_symbol:
    # --- 2. Show Key Metrics ---
    st.subheader(f"Key Metrics for {ticker_symbol}")

    # Get the row of data for the selected stock
    stock_data = info_db.loc[ticker_symbol]

    # Create columns for a "dashboard" look
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Price", f"${stock_data.get('currentPrice', 0):,.2f}")
    col2.metric("Market Cap", f"${stock_data.get('marketCap', 0):,.0f}")
    col3.metric("P/E (Forward)", f"{stock_data.get('forwardPE', 0):.2f}")
    col4.metric("PEG Ratio", f"{stock_data.get('pegRatio', 0):.2f}")

    # --- 4. Show All Raw Data ---
    with st.expander("Show All Raw Summary Data"):
        st.dataframe(stock_data)
