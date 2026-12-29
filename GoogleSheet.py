from stockList import stocks
import pandas as pd
import time
import os
import yfinance as yahooFinance
from requests.exceptions import HTTPError
import numpy as np  # Added for handling NaN and Inf float values

UPDATE_FINANCIALS = False
# --- IMPORTANT: GOOGLE SHEETS SETUP (Requires 'gspread' and Authentication) ---
# You need to install the gspread library: pip install gspread pandas
# You must also follow the gspread documentation to set up a Google Service Account
# and save the credentials JSON file in the same directory as this script.
GOOGLE_SHEET_CREDENTIALS_FILE = 'service_account.json'  # UPDATED
# Updated based on your previous output
GOOGLE_SHEET_TITLE = 'Google Finance Investment Tracker'

# Mapping of the generated data to the target sheet names in your Google Sheet
SHEET_CONFIG = {  # UPDATED
    'info_data': 'data',
    'quarterly_financials': 'qtrlypl',
    'quarterly_balance_sheets': 'qtrlybs',
    'quarterly_cashflow': 'qtrlycf',
    'annual_financials': 'pl',
    'annual_balance_sheets': 'bs',
    'annual_cashflow': 'cf',
}

# --- 1. CONFIGURATION (Edit these sections) ---

# Variable to control the heavy financial statement download
# Set to False to only update the faster .info data.

# Stock list (use a small list for quick testing)

# --- FIELDS FOR STOCK INFO (.info endpoint data) ---
# NOTE: The 'industry' field is required here for the Sector lookup in financial statements.
INFO_FIELDS = [
    'Stock',
    'country',
    'industry',
    'fullTimeEmployees',
    'beta',
    'trailingPE',
    'forwardPE',
    'marketCap',
    'allTimeHigh',
    'allTimeLow',
    'fiftyDayAverage',
    'twoHundredDayAverage',
    'enterpriseValue',
    'profitMargins',
    'sharesShort',
    'sharesShortPriorMonth',
    'sharesShortPreviousMonthDate',
    'heldPercentInsiders',
    'heldPercentInstitutions',
    'shortPercentOfFloat',
    'bookValue',
    'earningsQuarterlyGrowth',
    'netIncomeToCommon',
    'trailingEps',
    'forwardEps',
    'currentPrice',
    'targetHighPrice',
    'targetLowPrice',
    'targetMeanPrice',
    'targetMedianPrice',
    'recommendationKey',
    'numberOfAnalystOpinions',
    'totalCash',
    'ebitda',
    'totalDebt',
    'totalRevenue',
    'grossProfits',
    'freeCashflow',
    'operatingCashflow',
    'earningsGrowth',
    'revenueGrowth',
    'grossMargins',
    'ebitdaMargins',
    'trailingPegRatio',
]

# --- FIELDS FOR FINANCIAL STATEMENTS (Used for both Annual and Quarterly) ---
STATEMENT_FIELDS = {
    'FINANCIALS': [  # Income Statement
        'EBITDA',
        'Interest Expense',
        'Basic EPS',
        'Operating Expense',
        'Net Income',
        'Selling General And Administration',
        'Gross Profit',
        'Cost Of Revenue',
        'Total Revenue',
    ],
    'BALANCE_SHEET': [
        'Total Debt',
        'Working Capital',
        'Stockholders Equity',
        'Retained Earnings',
        'Common Stock',
        'Total Liabilities Net Minority Interest',
        'Total Assets',
        'Cash And Cash Equivalents',
    ],
    'CASHFLOW': [
        'Free Cash Flow',
        'Financing Cash Flow',
        'Operating Cash Flow',
    ]
}

# --- 2. HELPER FUNCTIONS ---


def _process_statement_df(df, stock, required_fields):
    """Filters, transposes, and standardizes a financial statement DataFrame."""
    if df.empty:
        return pd.DataFrame()

    # Transpose so Dates are rows and Metrics are columns
    df = df.transpose()
    df.index.name = 'Date'
    df = df.reset_index()
    df['Stock'] = stock

    # Define the standardized column order: Ticker, Date, Metrics
    base_cols = ['Stock', 'Date']
    # Filter for only the desired fields that actually exist and are in the list
    # NOTE: The final ordering will be enforced in Section 4
    desired_cols = base_cols + \
        [col for col in required_fields if col in df.columns]

    # Filter the DataFrame to the desired, standardized columns
    return df[desired_cols]


def _process_info_data(info, stock, required_fields):
    """Filters and standardizes the .info dictionary into a DataFrame row."""
    # Convert single dictionary into a DataFrame for easier filtering
    info_df = pd.DataFrame([info])

    # Filter for only the desired fields that actually exist
    desired_cols = [col for col in required_fields if col in info_df.columns]

    # Ensure 'Stock' is the first column, if present
    if 'Stock' in desired_cols:
        desired_cols.remove('Stock')
        desired_cols.insert(0, 'Stock')

    return info_df[desired_cols]


# --- 3. CORE FETCHING FUNCTION ---

def fetch_and_standardize_data(tickers):
    """Fetches, filters, and standardizes data from YFinance."""

    # --- Lists to hold all our standardized data ---
    data_store = {
        'info_data': [],
        'quarterly_financials': [],
        'quarterly_balance_sheets': [],
        'quarterly_cashflow': [],
        'annual_financials': [],
        'annual_balance_sheets': [],
        'annual_cashflow': [],
    }

    total_stocks = len(tickers)
    print(f"Starting data fetch for {total_stocks} stocks...")

    for i, stock in enumerate(tickers):
        while True:
            try:
                todayData = yahooFinance.Ticker(stock)

                # --- 1. Get and Process .info data ---
                info = todayData.info
                info['Stock'] = stock
                filtered_info = _process_info_data(info, stock, INFO_FIELDS)
                data_store['info_data'].append(filtered_info)

                print(f"Processed stock {i+1}/{total_stocks}: {stock} (Info)")

                # --- 2. Conditional Financials Download ---
                if UPDATE_FINANCIALS:
                    # Quarterly Statements
                    data_store['quarterly_financials'].append(_process_statement_df(
                        todayData.quarterly_financials, stock, STATEMENT_FIELDS['FINANCIALS']))
                    data_store['quarterly_balance_sheets'].append(_process_statement_df(
                        todayData.quarterly_balance_sheet, stock, STATEMENT_FIELDS['BALANCE_SHEET']))
                    data_store['quarterly_cashflow'].append(_process_statement_df(
                        todayData.quarterly_cashflow, stock, STATEMENT_FIELDS['CASHFLOW']))

                    # Annual Statements
                    data_store['annual_financials'].append(_process_statement_df(
                        todayData.financials, stock, STATEMENT_FIELDS['FINANCIALS']))
                    data_store['annual_balance_sheets'].append(_process_statement_df(
                        todayData.balance_sheet, stock, STATEMENT_FIELDS['BALANCE_SHEET']))
                    data_store['annual_cashflow'].append(_process_statement_df(
                        todayData.cashflow, stock, STATEMENT_FIELDS['CASHFLOW']))

                    print(
                        f"Processed stock {i+1}/{total_stocks}: {stock} (Financials)")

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

    # --- 4. Consolidate and Clean all data ---
    final_dfs = {}

    # 4a. Consolidate Info Data first and ENFORCE COLUMN ORDER
    info_df = pd.concat(
        data_store['info_data'], ignore_index=True) if data_store['info_data'] else pd.DataFrame()

    # ENFORCE COLUMN ORDER for INFO DATA
    info_final_cols = [col for col in INFO_FIELDS if col in info_df.columns]
    final_dfs['info_data'] = info_df[info_final_cols]

    # Create the lookup table for Sector (using 'industry' field)
    info_lookup_df = info_df[['Stock', 'industry']].rename(
        columns={'industry': 'Sector'})

    # 4b. Process Financial Statements
    for key in data_store:
        if key == 'info_data':
            continue

        df_list = data_store[key]
        if df_list:
            df = pd.concat(df_list, ignore_index=True)

            # Convert 'Date' to datetime and sort by Stock and Date
            if 'Date' in df.columns:
                df['Date'] = pd.to_datetime(df['Date'], errors='coerce')

            # --- FIX: Sort by Date Descending (latest date first) for XLOOKUP ---
            # Sort by Stock Ascending, then Date Descending
            df = df.sort_values(by=['Stock', 'Date'], ascending=[
                                True, False]).reset_index(drop=True)

            # --- NEW FEATURE 1: Add Sector from Info Data ---
            if not info_lookup_df.empty:
                df = df.merge(info_lookup_df, on='Stock', how='left')

            # --- NEW FEATURE 2: Add Running Count ---
            # NOTE: Count is now 1 for the latest (most recent) entry
            df['Count'] = df.groupby('Stock').cumcount() + 1

            # --- ENFORCE FINAL COLUMN ORDER for FINANCIAL STATEMENTS ---

            # --- FIX FOR KeyError: 'SHEETS' ---
            # Determine the statement type key correctly:
            if 'balance_sheets' in key:
                statement_type = 'BALANCE_SHEET'
            elif 'financials' in key:
                statement_type = 'FINANCIALS'
            elif 'cashflow' in key:
                statement_type = 'CASHFLOW'
            else:
                # Should not happen with current data_store keys, but safe guard
                continue

            # Define the final order: Fixed Columns + Metrics (in user-defined order)
            fixed_cols = ['Stock', 'Date', 'Sector', 'Count']
            metric_cols = [
                col for col in STATEMENT_FIELDS[statement_type] if col in df.columns]

            final_col_order = fixed_cols + metric_cols

            # Filter the DataFrame to the final, enforced column order
            final_dfs[key] = df[final_col_order]
        else:
            # Ensure a DataFrame is returned even if empty
            final_dfs[key] = pd.DataFrame()

    return final_dfs

# --- 5. GOOGLE SHEET UPLOAD FUNCTION ---


def upload_to_google_sheet(data_frames, sheet_config):
    """
    Saves the DataFrames to local CSVs and uploads them to the Google Sheet.
    """
    print("\nStarting Google Sheet Upload Process...")

    try:
        import gspread
    except ImportError:
        print(
            "\nERROR: 'gspread' library not found. Please run: pip install gspread pandas")
        print("Skipping Google Sheet upload.")
        return

    try:
        # Authenticate using the service account credentials file
        gc = gspread.service_account(filename=GOOGLE_SHEET_CREDENTIALS_FILE)

        # Open the target spreadsheet by title
        sh = gc.open(GOOGLE_SHEET_TITLE)
        print(
            f"Successfully connected to Google Sheet: '{GOOGLE_SHEET_TITLE}'")

        success_count = 0
        for data_key, df in data_frames.items():
            sheet_name = sheet_config.get(data_key)
            if df.empty or sheet_name is None:
                print(f"Skipping {data_key} (Empty or no sheet configured).")
                continue

            # --- CRITICAL FIX 1: Handle non-compliant float values (NaN, inf) ---
            # These values cause the "Out of range float values are not JSON compliant" error.
            # Replace them with None, which gspread treats as an empty cell.
            df_to_upload = df.copy()
            df_to_upload = df_to_upload.replace(
                [np.inf, -np.inf, np.nan], None)
            # ------------------------------------------------------------------

            # --- CRITICAL FIX 2: Convert Timestamps to Strings for GSpread ---
            # Pandas DataFrames contain Timestamp objects which are not JSON serializable.
            # We convert all datetime columns to standard ISO date strings before upload.
            datetime_cols = df_to_upload.select_dtypes(
                include=['datetime64[ns]']).columns
            if not datetime_cols.empty:
                df_to_upload[datetime_cols] = df_to_upload[datetime_cols].apply(
                    lambda x: x.dt.strftime('%Y-%m-%d')
                )
            # ------------------------------------------------------------------

            # 1. Save to local CSV (for backup/review) - using the date-safe copy
            csv_filename = f'filtered_{data_key}.csv'
            df_to_upload.to_csv(csv_filename, index=False)

            # 2. Get the worksheet (create it if it doesn't exist)
            try:
                worksheet = sh.worksheet(sheet_name)
            except gspread.WorksheetNotFound:
                print(
                    f"Worksheet '{sheet_name}' not found. Creating new sheet.")
                # We need to use the number of columns from the df_to_upload to ensure the sheet is created large enough
                worksheet = sh.add_worksheet(
                    title=sheet_name, rows=1000, cols=len(df_to_upload.columns))

            # 3. Clear existing data and upload new data
            worksheet.clear()
            # Use the date-safe DataFrame (df_to_upload) for the final upload
            worksheet.update([df_to_upload.columns.values.tolist()
                              ] + df_to_upload.values.tolist(), 'A1')

            # Apply basic formatting (optional)
            worksheet.format("A1:ZZ1", {"textFormat": {"bold": True}})

            print(
                f"--> Successfully updated sheet '{sheet_name}' with {len(df_to_upload)} rows.")
            success_count += 1

        print(
            f"\nUpload complete! Total {success_count} sheets updated in '{GOOGLE_SHEET_TITLE}'.")

    except gspread.exceptions.APIError as e:
        print(f"\nGOOGLE SHEETS API ERROR: Check if the Service Account is shared with the Sheet owner.")
        print(f"Details: {e}")
    except FileNotFoundError:
        print(
            f"\nCREDENTIALS ERROR: Could not find '{GOOGLE_SHEET_CREDENTIALS_FILE}'.")
        print("Please ensure your Google Service Account JSON file is correctly named and located.")
    except Exception as e:
        print(f"\nAn unexpected error occurred during upload: {e}")


# --- 6. MAIN EXECUTION ---
if __name__ == "__main__":

    print("--- YFinance Da ta Fetcher and Google Sheets Uploader ---")

    # 1. Fetch and standardize the data
    all_data = fetch_and_standardize_data(stocks)

    # 2. Upload the consolidated, filtered data to Google Sheets
    upload_to_google_sheet(all_data, SHEET_CONFIG)

    print("\nProgram finished.")
