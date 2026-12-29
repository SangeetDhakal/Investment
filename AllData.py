import pandas as pd
import time
import yfinance as yahooFinance
from stockList import stocks


def fetch_stock_summary(tickers):
    all_data = []
    total_stocks = len(tickers)

    print(f"Starting data fetch for {total_stocks} stocks...")

    for i, stock in enumerate(tickers):
        try:
            t = yahooFinance.Ticker(stock)
            info = t.info

            # 1. Valuation & Margin Ratios
            row = {
                'Stock': stock,
                'Name': info.get('shortName'),
                'Price': info.get('currentPrice'),
                'MarketCap': info.get('marketCap'),
                'FullTimeEmployee': info.get('fullTimeEmployees'),
                'Trailing_PE': info.get('forwardPE'),
                'Forward_PE': info.get('trailingPE'),
                'Profit Margin': info.get('profitMargins'),
                'Op_Margin_%': info.get('operatingMargins') * 100 if info.get('operatingMargins') else None,
            }

            # 2. Fetch All Statements (Quarterly and Annual)
            q_fin, q_cf, q_bal = t.quarterly_financials.T, t.quarterly_cashflow.T, t.quarterly_balance_sheet.T
            a_fin, a_cf, a_bal = t.financials.T, t.cashflow.T, t.balance_sheet.T

            # --- PROCESS QUARTERLY DATA (Q1 to Q5) ---
            if not q_fin.empty:
                df_q = pd.DataFrame(index=q_fin.index)
                df_q['Rev'] = q_fin['Total Revenue'] if 'Total Revenue' in q_fin else None
                df_q['Earn'] = q_fin['Net Income'] if 'Net Income' in q_fin else None
                if not q_cf.empty:
                    df_q['OCF'] = q_cf['Operating Cash Flow'] if 'Operating Cash Flow' in q_cf else None
                if not q_bal.empty:
                    df_q['Shares'] = q_bal['Ordinary Shares Number'] if 'Ordinary Shares Number' in q_bal else None

                df_q = df_q.sort_index(ascending=False)
                row['Latest_Q_Date'] = df_q.index[0].strftime(
                    '%Y-%m-%d') if not df_q.empty else None

                # Growth Percentages
                if len(df_q) >= 2:
                    row['Rev_QoQ_%'] = (
                        (df_q['Rev'].iloc[0] / df_q['Rev'].iloc[1]) - 1) * 100 if df_q['Rev'].iloc[1] else 0
                if len(df_q) >= 5:
                    row['Rev_YoY_%'] = (
                        (df_q['Rev'].iloc[0] / df_q['Rev'].iloc[4]) - 1) * 100 if df_q['Rev'].iloc[4] else 0

                # Fill Q1-Q5 Columns
                for idx in range(min(5, len(df_q))):
                    row[f'Rev_Q{idx+1}'] = df_q['Rev'].iloc[idx]
                    row[f'Earn_Q{idx+1}'] = df_q['Earn'].iloc[idx]
                    row[f'OCF_Q{idx+1}'] = df_q['OCF'].iloc[idx] if 'OCF' in df_q else None
                    row[f'Shares_Q{idx+1}'] = df_q['Shares'].iloc[idx] if 'Shares' in df_q else None

            # --- PROCESS ANNUAL DATA (Y1 to Y5) ---
            if not a_fin.empty:
                df_a = pd.DataFrame(index=a_fin.index)
                df_a['Rev'] = a_fin['Total Revenue'] if 'Total Revenue' in a_fin else None
                df_a['Earn'] = a_fin['Net Income'] if 'Net Income' in a_fin else None
                if not a_cf.empty:
                    df_a['OCF'] = a_cf['Operating Cash Flow'] if 'Operating Cash Flow' in a_cf else None
                if not a_bal.empty:
                    df_a['Shares'] = a_bal['Ordinary Shares Number'] if 'Ordinary Shares Number' in a_bal else None

                df_a = df_a.sort_index(ascending=False)
                row['Latest_Year_Date'] = df_a.index[0].strftime(
                    '%Y-%m-%d') if not df_a.empty else None

                # Annual Growth
                if len(df_a) >= 2:
                    row['Annual_Rev_Growth_%'] = (
                        (df_a['Rev'].iloc[0] / df_a['Rev'].iloc[1]) - 1) * 100 if df_a['Rev'].iloc[1] else 0

                # Fill Y1-Y5 Columns
                for idx in range(min(4, len(df_a))):
                    row[f'Rev_Y{idx+1}'] = df_a['Rev'].iloc[idx]
                    row[f'Earn_Y{idx+1}'] = df_a['Earn'].iloc[idx]
                    row[f'OCF_Y{idx+1}'] = df_a['OCF'].iloc[idx] if 'OCF' in df_a else None
                    row[f'Shares_Y{idx+1}'] = df_a['Shares'].iloc[idx] if 'Shares' in df_a else None

            all_data.append(row)
            print(f"Processed {i+1}/{total_stocks}: {stock}")
            time.sleep(0.2)

        except Exception as e:
            print(f"Error processing {stock}: {e}")

    # --- CSV Organization & Export ---
    if all_data:
        final_df = pd.DataFrame(all_data)

        # Categorize columns to keep them together in blocks
        base = ['Stock', 'Name', 'Price', 'MarketCap', 'PEG_Ratio',
                'Forward_PE', 'Op_Margin_%', 'Latest_Q_Date', 'Latest_Year_Date']
        growth = ['Rev_QoQ_%', 'Rev_YoY_%', 'Annual_Rev_Growth_%']

        # Generic block gatherer
        def get_cols(prefix): return sorted(
            [c for c in final_df.columns if c.startswith(prefix) and '%' not in c])

        q_blocks = get_cols('Rev_Q') + get_cols('Earn_Q') + \
            get_cols('OCF_Q') + get_cols('Shares_Q')
        y_blocks = get_cols('Rev_Y') + get_cols('Earn_Y') + \
            get_cols('OCF_Y') + get_cols('Shares_Y')

        ordered_cols = base + growth + q_blocks + y_blocks
        final_df = final_df[[c for c in ordered_cols if c in final_df.columns]]

        final_df.to_csv('stock_full_report.csv', index=False)
        print(f"\nReport complete! Exported to 'stock_full_report.csv'")
    else:
        print("No data collected.")


if __name__ == "__main__":
    fetch_stock_summary(stocks)
