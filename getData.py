import pandas as pd
import time
from requests.exceptions import HTTPError  # For the 429 error check
import yfinance as yahooFinance
from stockList import stocks


def fetch_all_stock_data(tickers):
    """
    Fetches ALL available .info data AND historical financials
    (both quarterly and annual) for a list of tickers.
    """

    # --- Lists to hold all our data ---
    all_info_data = []

    # Quarterly lists
    all_quarterly_financials = []
    all_quarterly_balance_sheets = []
    all_quarterly_cashflow = []

    # --- NEW: Annual lists ---
    all_annual_financials = []
    all_annual_balance_sheets = []
    all_annual_cashflow = []

    total_stocks = len(tickers)

    print(f"Starting data fetch for {total_stocks} stocks...")

    for i, stock in enumerate(tickers):
        while True:
            try:
                # 1. Get the Ticker object
                todayData = yahooFinance.Ticker(stock)

                # --- 2. Get the .info dictionary ---
                info = todayData.info
                info['Stock'] = stock
                all_info_data.append(info)

                # --- 3. Get Quarterly Financials ---
                fin_q = todayData.quarterly_financials
                if not fin_q.empty:
                    fin_q = fin_q.transpose()
                    fin_q['Stock'] = stock
                    all_quarterly_financials.append(fin_q)

                bal_q = todayData.quarterly_balance_sheet
                if not bal_q.empty:
                    bal_q = bal_q.transpose()
                    bal_q['Stock'] = stock
                    all_quarterly_balance_sheets.append(bal_q)

                cf_q = todayData.quarterly_cashflow
                if not cf_q.empty:
                    cf_q = cf_q.transpose()
                    cf_q['Stock'] = stock
                    all_quarterly_cashflow.append(cf_q)

                # --- 4. NEW: Get Annual Financials ---
                fin_a = todayData.financials
                if not fin_a.empty:
                    fin_a = fin_a.transpose()
                    fin_a['Stock'] = stock
                    all_annual_financials.append(fin_a)

                bal_a = todayData.balance_sheet
                if not bal_a.empty:
                    bal_a = bal_a.transpose()
                    bal_a['Stock'] = stock
                    all_annual_balance_sheets.append(bal_a)

                cf_a = todayData.cashflow
                if not cf_a.empty:
                    cf_a = cf_a.transpose()
                    cf_a['Stock'] = stock
                    all_annual_cashflow.append(cf_a)
                # --- END OF NEW SECTION ---

                print(f"Processed stock {i+1}/{total_stocks}: {stock}")

                time.sleep(0.10)  # Keep the polite delay
                break  # Success, go to next stock

            except HTTPError as e:
                if e.response.status_code == 429:  # Too many requests
                    print(
                        f"Rate limit hit for {stock}. Retrying after a 60s delay...")
                    time.sleep(60)
                else:
                    print(f"HTTP error for {stock}: {e}")
                    break
            except Exception as e:
                print(f"Error processing {stock}: {e}")
                break

    print("Data collection complete!")

    # --- 5. Save all the data to separate files ---

    # Save the .info data
    if all_info_data:
        info_df = pd.DataFrame(all_info_data)
        if 'Stock' in info_df.columns:
            cols = list(info_df.columns)
            cols.pop(cols.index('Stock'))
            info_df = info_df[['Stock'] + cols]
        info_df.to_csv('alldata_ALL_FIELDS.csv', index=False)
        print(f"Successfully saved all .info data to 'alldata_ALL_FIELDS.csv'")
    else:
        print("No .info data was collected.")

    # --- Save Quarterly Data ---
    if all_quarterly_financials:
        fin_q_df = pd.concat(all_quarterly_financials)
        fin_q_df.to_csv('all_quarterly_financials.csv', index=True)
        print(f"Successfully saved all Quarterly Income Statements to 'all_quarterly_financials.csv'")
    else:
        print("No quarterly financials were collected.")

    if all_quarterly_balance_sheets:
        bal_q_df = pd.concat(all_quarterly_balance_sheets)
        bal_q_df.to_csv('all_quarterly_balance_sheets.csv', index=True)
        print(f"Successfully saved all Quarterly Balance Sheets to 'all_quarterly_balance_sheets.csv'")
    else:
        print("No quarterly balance sheets were collected.")

    if all_quarterly_cashflow:
        cf_q_df = pd.concat(all_quarterly_cashflow)
        cf_q_df.to_csv('all_quarterly_cashflow.csv', index=True)
        print(f"Successfully saved all Quarterly Cash Flow Statements to 'all_quarterly_cashflow.csv'")
    else:
        print("No quarterly cash flow statements were collected.")

    # --- NEW: Save Annual Data ---
    if all_annual_financials:
        fin_a_df = pd.concat(all_annual_financials)
        fin_a_df.to_csv('all_annual_financials.csv', index=True)
        print(f"Successfully saved all Annual Income Statements to 'all_annual_financials.csv'")
    else:
        print("No annual financials were collected.")

    if all_annual_balance_sheets:
        bal_a_df = pd.concat(all_annual_balance_sheets)
        bal_a_df.to_csv('all_annual_balance_sheets.csv', index=True)
        print(f"Successfully saved all Annual Balance Sheets to 'all_annual_balance_sheets.csv'")
    else:
        print("No annual balance sheets were collected.")

    if all_annual_cashflow:
        cf_a_df = pd.concat(all_annual_cashflow)
        cf_a_df.to_csv('all_annual_cashflow.csv', index=True)
        print(f"Successfully saved all Annual Cash Flow Statements to 'all_annual_cashflow.csv'")
    else:
        print("No annual cash flow statements were collected.")
    # --- END OF NEW SECTION ---


# --- Main execution ---
if __name__ == "__main__":

    # Reminder: Make sure you have the latest yfinance and curl_cffi
    # pip install yfinance --upgrade
    # pip install curl_cffi

    fetch_all_stock_data(stocks)
