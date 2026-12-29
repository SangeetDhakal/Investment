import pandas as pd
import time
import yfinance as yahooFinance
from stockList import stocks  # Ensure this file exists with your 'stocks' list


def fetch_stock_summary(tickers):
    all_data = []
    total_stocks = len(tickers)

    print(
        f"Starting Analysis (With YoY OCF & Dilution) for {total_stocks} stocks...")

    for i, stock in enumerate(tickers):
        try:
            t = yahooFinance.Ticker(stock)

            # --- 1. Basic Info ---
            try:
                info = t.info
            except:
                info = {}

            price = info.get('currentPrice') or info.get('regularMarketPrice')
            market_cap = info.get('marketCap')
            high_52 = info.get('fiftyTwoWeekHigh')

            # Metrics
            total_cash = info.get('totalCash')
            cash_to_mc = (
                total_cash / market_cap) if (total_cash and market_cap) else None
            fallen_angel = (price / high_52) if (price and high_52) else None
            short_float = info.get('shortPercentOfFloat')

            row = {
                # Base Info
                'Stock': stock,
                'Name': info.get('shortName'),
                'Sector': info.get('industry'),
                'Price': price,
                'MarketCap': market_cap,

                # --- RATIOS ---
                'PS_Ratio_TTM': None,
                'PS_Ratio_RunRate': None,
                'Fwd_PS_Ratio': None,

                'MC/GP_TTM': None,
                'MC/GP_RunRate': None,
                'Fwd_MC/GP': None,

                'MC/OCF_TTM': None,
                'MC/OCF_RunRate': None,

                # --- GROWTH DRIVERS (The New Block) ---
                'Latest_Q_Rev_YoY_%': None,
                'Latest_Q_GP_YoY_%': None,
                'Latest_Q_OCF_YoY_%': None,    # NEW
                'Latest_Q_Shares_YoY_%': None,  # NEW

                'Cash_to_MC': cash_to_mc,
                'Fallen_Angel_Ratio': fallen_angel,
                'Short_Float_%': short_float * 100 if short_float else None,
            }

            # --- 2. Fetch Financials ---
            q_fin = t.quarterly_financials.T
            q_cf = t.quarterly_cashflow.T
            q_bal = t.quarterly_balance_sheet.T
            a_fin = t.financials.T
            a_cf = t.cashflow.T
            a_bal = t.balance_sheet.T

            # --- PROCESS QUARTERLY DATA ---
            if not q_fin.empty:
                df_q = pd.DataFrame(index=q_fin.index)

                def get_col(df, possible_names):
                    for name in possible_names:
                        if name in df.columns:
                            return df[name]
                    return pd.Series([None]*len(df), index=df.index)

                df_q['Rev'] = get_col(
                    q_fin, ['Total Revenue', 'Operating Revenue'])
                df_q['Earn'] = get_col(
                    q_fin, ['Net Income', 'Net Income Common Stockholders'])
                df_q['GP'] = get_col(q_fin, ['Gross Profit'])
                df_q['OpInc'] = get_col(q_fin, ['Operating Income'])
                df_q['OpEx'] = df_q['Rev'] - df_q['OpInc']

                if not q_cf.empty:
                    df_q['OCF'] = get_col(
                        q_cf, ['Operating Cash Flow', 'Total Cash From Operating Activities'])
                else:
                    df_q['OCF'] = None

                if not q_bal.empty:
                    df_q['Shares'] = get_col(
                        q_bal, ['Ordinary Shares Number', 'Share Issued'])
                else:
                    df_q['Shares'] = None

                df_q = df_q.sort_index(ascending=False)

                # --- A. CALCULATE TTM ---
                ttm_rev = None
                ttm_gp = None

                if len(df_q) >= 4:
                    ttm_rev = df_q['Rev'].iloc[:4].sum()
                    ttm_gp = df_q['GP'].iloc[:4].sum()
                    ttm_ocf = df_q['OCF'].iloc[:4].sum(
                    ) if df_q['OCF'].notna().any() else None

                    if ttm_rev and market_cap:
                        row['PS_Ratio_TTM'] = market_cap / ttm_rev
                    if ttm_gp and market_cap:
                        row['MC/GP_TTM'] = market_cap / ttm_gp
                    if ttm_ocf and market_cap:
                        row['MC/OCF_TTM'] = market_cap / ttm_ocf

                # --- B. CALCULATE RUN RATE ---
                if len(df_q) >= 1:
                    latest_q = df_q.iloc[0]
                    if latest_q['Rev']:
                        row['PS_Ratio_RunRate'] = market_cap / \
                            (latest_q['Rev'] * 4)
                    if latest_q['GP']:
                        row['MC/GP_RunRate'] = market_cap / \
                            (latest_q['GP'] * 4)
                    if latest_q['OCF']:
                        row['MC/OCF_RunRate'] = market_cap / \
                            (latest_q['OCF'] * 4)

                # --- C. CALCULATE YoY GROWTH & PROJECTIONS ---
                # Compare Q1 (Current) vs Q5 (Same Q Last Year)
                if len(df_q) >= 5:
                    q1 = df_q.iloc[0]
                    q5 = df_q.iloc[4]

                    # 1. Revenue YoY
                    if q1['Rev'] and q5['Rev'] and q5['Rev'] != 0:
                        rev_growth_rate = (q1['Rev'] - q5['Rev']) / q5['Rev']
                        row['Latest_Q_Rev_YoY_%'] = rev_growth_rate * 100
                        # Fwd Projection
                        if ttm_rev:
                            fwd_rev = ttm_rev * (1 + rev_growth_rate)
                            if fwd_rev > 0 and market_cap:
                                row['Fwd_PS_Ratio'] = market_cap / fwd_rev

                    # 2. Gross Profit YoY
                    if q1['GP'] and q5['GP'] and q5['GP'] != 0:
                        gp_growth_rate = (q1['GP'] - q5['GP']) / q5['GP']
                        row['Latest_Q_GP_YoY_%'] = gp_growth_rate * 100
                        # Fwd Projection
                        if ttm_gp:
                            fwd_gp = ttm_gp * (1 + gp_growth_rate)
                            if fwd_gp > 0 and market_cap:
                                row['Fwd_MC/GP'] = market_cap / fwd_gp

                    # 3. OCF YoY (NEW)
                    if q1['OCF'] is not None and q5['OCF'] is not None and q5['OCF'] != 0:
                        # Use abs() for denominator to handle negative-to-positive flips correctly
                        ocf_growth = (q1['OCF'] - q5['OCF']) / abs(q5['OCF'])
                        row['Latest_Q_OCF_YoY_%'] = ocf_growth * 100

                    # 4. Shares Dilution YoY (NEW)
                    if q1['Shares'] and q5['Shares']:
                        share_growth = (
                            q1['Shares'] - q5['Shares']) / q5['Shares']
                        row['Latest_Q_Shares_YoY_%'] = share_growth * 100

                # --- FILL QUARTERLY COLUMNS ---
                for idx in range(min(5, len(df_q))):
                    curr = df_q.iloc[idx]
                    suffix = f"_Q{idx+1}"

                    row[f'Rev{suffix}'] = curr['Rev']
                    row[f'Earn{suffix}'] = curr['Earn']
                    row[f'OCF{suffix}'] = curr['OCF']
                    row[f'GP{suffix}'] = curr['GP']

                    gm_pct = (curr['GP'] / curr['Rev'] *
                              100) if (curr['GP'] and curr['Rev']) else None
                    op_margin_pct = (
                        curr['OpInc'] / curr['Rev'] * 100) if (curr['OpInc'] and curr['Rev']) else None

                    row[f'GM_%{suffix}'] = gm_pct
                    row[f'Op_Margin_%{suffix}'] = op_margin_pct

                    # QoQ Deltas
                    if idx + 1 < len(df_q):
                        prev = df_q.iloc[idx+1]

                        # GM Delta
                        prev_gm = (
                            prev['GP'] / prev['Rev'] * 100) if (prev['GP'] and prev['Rev']) else None
                        if gm_pct is not None and prev_gm is not None:
                            row[f'GM_Delta{suffix}'] = gm_pct - prev_gm

                        # Op Margin Delta
                        prev_op = (
                            prev['OpInc'] / prev['Rev'] * 100) if (prev['OpInc'] and prev['Rev']) else None
                        if op_margin_pct is not None and prev_op is not None:
                            row[f'Op_Margin_Delta{suffix}'] = op_margin_pct - prev_op

                        # Op Leverage
                        if curr['Rev'] and prev['Rev'] and curr['OpEx'] and prev['OpEx']:
                            rev_growth = (curr['Rev'] / prev['Rev']) - 1
                            opex_growth = (curr['OpEx'] / prev['OpEx']) - 1
                            row[f'Op_Lev{suffix}'] = (
                                rev_growth - opex_growth) * 100

                        # OCF Growth QoQ
                        if curr['OCF'] and prev['OCF'] and prev['OCF'] != 0:
                            row[f'OCF_Growth_%{suffix}'] = (
                                (curr['OCF'] - prev['OCF']) / abs(prev['OCF'])) * 100

                    if curr['OCF'] is not None and curr['Earn'] is not None:
                        row[f'CF_vs_NI{suffix}'] = curr['OCF'] - curr['Earn']

            # --- PROCESS ANNUAL DATA ---
            if not a_fin.empty:
                df_a = pd.DataFrame(index=a_fin.index)
                df_a['Rev'] = get_col(
                    a_fin, ['Total Revenue', 'Operating Revenue'])
                df_a['Earn'] = get_col(
                    a_fin, ['Net Income', 'Net Income Common Stockholders'])
                df_a['GP'] = get_col(a_fin, ['Gross Profit'])
                if not a_cf.empty:
                    df_a['OCF'] = get_col(
                        a_cf, ['Operating Cash Flow', 'Total Cash From Operating Activities'])
                else:
                    df_a['OCF'] = None
                if not a_bal.empty:
                    df_a['Shares'] = get_col(
                        a_bal, ['Ordinary Shares Number', 'Share Issued'])
                else:
                    df_a['Shares'] = None

                df_a = df_a.sort_index(ascending=False)

                for idx in range(min(5, len(df_a))):
                    suffix = f"_Y{idx+1}"
                    curr = df_a.iloc[idx]
                    row[f'Rev{suffix}'] = curr['Rev']
                    row[f'Earn{suffix}'] = curr['Earn']
                    row[f'OCF{suffix}'] = curr['OCF']
                    row[f'Shares{suffix}'] = curr['Shares']
                    row[f'GP{suffix}'] = curr['GP']

            all_data.append(row)
            print(f"Processed {i+1}/{total_stocks}: {stock}")
            time.sleep(0.2)

        except Exception as e:
            print(f"Error processing {stock}: {e}")

    # --- EXPORT ---
    if all_data:
        final_df = pd.DataFrame(all_data)

        # 1. Base Info
        base_cols = [
            'Stock', 'Name', 'Sector', 'Price', 'MarketCap',
            'Latest_Q_Date', 'Latest_Year_Date'
        ]

        # 2. Main Ratios (TTM | Run Rate | Forward)
        ratio_cols = [
            'PS_Ratio_TTM', 'PS_Ratio_RunRate', 'Fwd_PS_Ratio',
            'MC/GP_TTM',    'MC/GP_RunRate',    'Fwd_MC/GP',
            'MC/OCF_TTM',   'MC/OCF_RunRate',

            # --- Growth Drivers Block (Requested Order) ---
            'Latest_Q_Rev_YoY_%',
            'Latest_Q_GP_YoY_%',
            'Latest_Q_OCF_YoY_%',    # New
            'Latest_Q_Shares_YoY_%',  # New

            'Fallen_Angel_Ratio', 'Cash_to_MC', 'Short_Float_%'
        ]

        # 3. Growth / Delta Block
        def get_q_pct_cols():
            cols = [c for c in final_df.columns if '_Q' in c]
            pct_cols = [c for c in cols if any(
                x in c for x in ['Growth_%', 'Delta', 'Op_Lev', 'Dilution_%'])]
            return sorted(pct_cols)

        growth_pct_cols = get_q_pct_cols()

        # 4. Raw Numbers
        def get_raw_cols():
            all_q = [c for c in final_df.columns if '_Q' in c]
            all_y = [c for c in final_df.columns if '_Y' in c]
            raw_q = [c for c in all_q if c not in growth_pct_cols]
            return sorted(raw_q) + sorted(all_y)

        raw_numbers_cols = get_raw_cols()

        ordered_cols = base_cols + ratio_cols + growth_pct_cols + raw_numbers_cols
        final_cols = [c for c in ordered_cols if c in final_df.columns]

        final_df = final_df[final_cols]
        final_df.to_csv('stock_full_report.csv', index=False)
        print(f"\nReport complete! Exported to 'stock_full_report.csv'")
    else:
        print("No data collected.")


if __name__ == "__main__":
    fetch_stock_summary(stocks)
