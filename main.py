import os
import requests
import pandas as pd
import akshare as ak
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ==========================================
# 1. 抓取 SPDR GLD 每日持倉 (akshare)
# ==========================================
def fetch_gld_akshare(days=250):
    df = ak.fund_gold_etf_holding_js()
    
    date_col = next(c for c in df.columns if "日期" in str(c) or "date" in str(c).lower())
    tonnes_col = next(c for c in df.columns if any(k in str(c) for k in ["总库存", "總庫存", "持仓", "持倉", "吨", "tonnes"]))
    
    out = pd.DataFrame()
    out["Date"] = pd.to_datetime(df[date_col], errors="coerce")
    out["GLD_Tonnes"] = pd.to_numeric(
        df[tonnes_col].astype(str).str.replace(",", "").str.strip(),
        errors="coerce"
    )
    out = out.dropna().sort_values("Date").drop_duplicates("Date").reset_index(drop=True)
    out["GLD_Daily_Chg"] = out["GLD_Tonnes"].diff().round(2)
    return out.tail(days).reset_index(drop=True)

# ==========================================
# 2. 抓取 CFTC COMEX 黃金期貨 COT 報告
# ==========================================
def fetch_cftc_gold_cot(weeks=52):
    url = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
    params = {
        "$where": "cftc_contract_market_code='088691'",  # COMEX Gold
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": weeks
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    df = pd.DataFrame(resp.json())
    
    out = pd.DataFrame()
    out["Date"] = pd.to_datetime(df["report_date_as_yyyy_mm_dd"])
    out["MM_Long"] = pd.to_numeric(df["m_money_positions_long_all"], errors="coerce")
    out["MM_Short"] = pd.to_numeric(df["m_money_positions_short_all"], errors="coerce")
    out["Open_Interest"] = pd.to_numeric(df["open_interest_all"], errors="coerce")
    
    out = out.sort_values("Date").reset_index(drop=True)
    out["MM_Net"] = out["MM_Long"] - out["MM_Short"]
    out["MM_WoW_Chg"] = out["MM_Net"].diff()
    return out

# ==========================================
# 3. 取得並對齊時間範圍
# ==========================================
gld_df = fetch_gld_akshare(days=250)
cot_df = fetch_cftc_gold_cot(weeks=52)

start_date = max(gld_df["Date"].min(), cot_df["Date"].min())
gld_plot = gld_df[gld_df["Date"] >= start_date].copy()
cot_plot = cot_df[cot_df["Date"] >= start_date].copy()

latest_gld = gld_plot.iloc[-1]
latest_cot = cot_plot.iloc[-1]

# ==========================================
# 4. 建立 Plotly 互動式三層圖表
# ==========================================
fig = make_subplots(
    rows=3, cols=1,
    shared_xaxes=True,
    vertical_spacing=0.06,
    row_heights=[0.50, 0.25, 0.25],
    specs=[
        [{"secondary_y": True}],
        [{"secondary_y": False}],
        [{"secondary_y": False}]
    ],
    subplot_titles=(
        f"SPDR GLD 總持倉 ({latest_gld['GLD_Tonnes']:.2f} 噸) vs CFTC 管理基金淨多頭 ({int(latest_cot['MM_Net']):,} 口)",
        "SPDR GLD 每日持倉增減（公噸）",
        "CFTC 管理基金每週淨倉位變化（口）"
    )
)

# --- 上圖左軸：GLD 總持倉 ---
fig.add_trace(
    go.Scatter(
        x=gld_plot["Date"],
        y=gld_plot["GLD_Tonnes"],
        name="SPDR GLD 持倉 (噸)",
        mode="lines",
        line=dict(color="#D4AF37", width=2.5),
        hovertemplate="GLD 持倉: %{y:.2f} 噸<extra></extra>"
    ),
    row=1, col=1, secondary_y=False
)

# --- 上圖右軸：CFTC 管理基金淨多頭 ---
fig.add_trace(
    go.Scatter(
        x=cot_plot["Date"],
        y=cot_plot["MM_Net"],
        name="CFTC 管理基金淨多頭 (口)",
        mode="lines+markers",
        line=dict(color="#29B6F6", width=2),
        marker=dict(size=5),
        hovertemplate="COT 淨多頭: %{y:,.0f} 口<extra></extra>"
    ),
    row=1, col=1, secondary_y=True
)

# --- 中圖：GLD 每日增減（綠增紅減） ---
gld_colors = ["#26A69A" if x >= 0 else "#EF5350" for x in gld_plot["GLD_Daily_Chg"].fillna(0)]
fig.add_trace(
    go.Bar(
        x=gld_plot["Date"],
        y=gld_plot["GLD_Daily_Chg"],
        name="GLD 單日增減 (噸)",
        marker_color=gld_colors,
        hovertemplate="GLD 單日變化: %{y:+.2f} 噸<extra></extra>"
    ),
    row=2, col=1
)

# --- 下圖：CFTC 每週變化（綠增紅減） ---
cot_colors = ["#26A69A" if x >= 0 else "#EF5350" for x in cot_plot["MM_WoW_Chg"].fillna(0)]
fig.add_trace(
    go.Bar(
        x=cot_plot["Date"],
        y=cot_plot["MM_WoW_Chg"],
        name="COT 週變化 (口)",
        marker_color=cot_colors,
        hovertemplate="COT 週變化: %{y:+,.0f} 口<extra></extra>"
    ),
    row=3, col=1
)

# ==========================================
# 5. 版面設定與時間區間按鈕
# ==========================================
fig.update_layout(
    title=dict(
        text=f"黃金機構籌碼監控儀表板（更新至 {latest_gld['Date'].strftime('%Y-%m-%d')}）",
        font=dict(size=20)
    ),
    template="plotly_dark",
    height=850,
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.03, xanchor="right", x=1),
    margin=dict(l=60, r=60, t=100, b=40)
)

fig.update_xaxes(
    rangeselector=dict(
        buttons=[
            dict(count=1, label="1個月", step="month", stepmode="backward"),
            dict(count=3, label="3個月", step="month", stepmode="backward"),
            dict(count=6, label="6個月", step="month", stepmode="backward"),
            dict(step="all", label="全部")
        ],
        bgcolor="#263238",
        activecolor="#D4AF37",
        font=dict(color="white")
    ),
    row=1, col=1
)

fig.update_yaxes(title_text="GLD (公噸)", color="#D4AF37", row=1, col=1, secondary_y=False)
fig.update_yaxes(title_text="COT 淨多頭 (口)", color="#29B6F6", row=1, col=1, secondary_y=True)
fig.update_yaxes(title_text="單日增減 (噸)", row=2, col=1)
fig.update_yaxes(title_text="週變化 (口)", row=3, col=1)

# ==========================================
# 6. 匯出成 HTML 供 GitHub Pages 部署
# ==========================================
os.makedirs("public", exist_ok=True)
output_file = "public/index.html"
fig.write_html(output_file, include_plotlyjs="cdn", full_html=True)
print(f"已成功匯出互動式網頁：{output_file}")
