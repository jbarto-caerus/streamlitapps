# trend_signals_streamlit_dashboard.py
# Run: streamlit run "trend_signals_streamlit_dashboard.py"

import pandas as pd
import streamlit as st
import altair as alt

st.set_page_config(page_title="Trend Signals Viewer", layout="wide")

# --- Keep the date slider white (track + handles) ---
st.markdown("""
<style>
.stSlider [data-baseweb="slider"] > div > div { background: #ffffff !important; box-shadow: inset 0 0 0 1px #dcdcdc !important; }
.stSlider [data-baseweb="slider"] > div > div > div { background: #ffffff !important; box-shadow: inset 0 0 0 1px #bfbfbf !important; }
.stSlider [data-baseweb="slider"] div[role="slider"] { background: #ffffff !important; border: 1px solid #bfbfbf !important; box-shadow: none !important; }
</style>
""", unsafe_allow_html=True)

# --- Config ---
DATA_PATH = "01_dashboards/01_trend_signals/trend_signals_20250904_180623.csv"

# Chart 1: base + optional overlays
BASE_SERIES = "Settle"
OPTIONAL_SERIES_1 = ["ma_7","ma_10","ma_20","ma_30","ma_50","ma_200","ema_5","ema_10","ema_20"]

# Chart 2: volume-type (bar chart; choose ONE to display)
CHART2_VARS = [
    "Volume",
    "OpenInterest",
    "OrderbookVolume",
    "VerticallyImpliedVolume",
    "SpreadVolume",
    "BlockVolume",
]

# Chart 3: signals (multiselect lines)
CHART3_VARS = [
    "ma_signal_0","ma_signal_1","ma_signal_2","ma_signal_3",
    "breakout_signal_0","breakout_signal_1","breakout_signal_2","breakout_signal_3",
    "momentum_signal_0","momentum_signal_1","momentum_signal_2","momentum_signal_3",
    "ma_signal","breakout_signal","momentum_signal","composite_signal",
    "trend_strength","macd_line","macd_signal","macd_histogram",
]

# Chart 4: broader technicals (multiselect lines)
CHART4_VARS = [
    "atr","plus_dm_smooth","minus_dm_smooth","plus_di","minus_di","dx","adx",
    "dmi_crossover_bullish","dmi_crossover_bearish",
    "stoch_k","stoch_d","stoch_k_slow","stoch_d_slow","stoch_overbought","stoch_oversold",
    "stoch_signal","stoch_crossover","stoch_crossover_slow",
    "roc",
    "bb_mid","bb_std","bb_upper","bb_lower","bb_width","bb_squeeze",
    "volume_spike","volume_divergence","volume_accumulation",
    "price_5d_momentum","volume_5d_ratio",
    "donchian_upper","donchian_lower","donchian_breakout_up","donchian_breakout_down",
    "swing_high","swing_low",
    "mtf_trend_agreement",
    "atr_low","large_move_threshold","large_candle","acceleration","large_candle_run","acceleration_extreme",
]

# Columns to request from CSV (only those that exist will actually be used)
USE_COLS = ["ticker","datetime","cyear","cname", BASE_SERIES] + OPTIONAL_SERIES_1 + CHART2_VARS + CHART3_VARS + CHART4_VARS

# --- Load & prep ---
@st.cache_data(show_spinner=False)
def load_data(path: str, use_cols: list) -> pd.DataFrame:
    # Read only available columns (ignore missing)
    sample = pd.read_csv(path, nrows=1)
    available = [c for c in use_cols if c in sample.columns]
    df = pd.read_csv(path, usecols=available)

    # Parse datetime (drop timezone if present)
    df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce", utc=True).dt.tz_convert(None)
    df = df.dropna(subset=["datetime"]).copy()
    return df

def coerce_numeric_inplace(df: pd.DataFrame, cols: list):
    """Cast booleans to float and coerce non-numeric/object columns to numeric where possible."""
    for col in cols:
        if col not in df.columns:
            continue
        if df[col].dtype == bool:
            df[col] = df[col].astype(float)
        elif not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = pd.to_numeric(df[col], errors="coerce")

try:
    df = load_data(DATA_PATH, USE_COLS)
except Exception as e:
    st.error(f"Failed to load data from:\n{DATA_PATH}\n\n{e}")
    st.stop()

# --- Sidebar filters ---
with st.sidebar:
    st.header("Filters")

    tickers = sorted(df["ticker"].dropna().unique().tolist())
    sel_ticker = st.selectbox("Ticker", tickers, index=0 if tickers else None)
    df_t = df[df["ticker"] == sel_ticker] if sel_ticker else df

    cyears = sorted(pd.Series(df_t["cyear"].dropna().unique()).tolist())
    sel_cyear = st.selectbox("Contract Year (cyear)", cyears, index=0 if cyears else None)
    df_tc = df_t[df_t["cyear"] == sel_cyear] if sel_cyear is not None else df_t

    cnames = sorted(pd.Series(df_tc["cname"].dropna().unique()).tolist(), key=lambda x: str(x))
    sel_cname = st.selectbox("Contract Name (cname)", cnames, index=0 if cnames else None)
    df_tcc = df_tc[df_tc["cname"] == sel_cname] if sel_cname is not None else df_tc

    st.divider()
    # Chart 1 selection
    chart1_opts = [s for s in OPTIONAL_SERIES_1 if s in df_tcc.columns]
    show_series_1 = st.multiselect(
        "Chart 1 — additional series",
        options=chart1_opts,
        default=[s for s in ["ma_20","ma_50","ma_200"] if s in chart1_opts],
        help="Settle is always shown."
    )

st.title("Trend Signals Viewer")
st.caption(f"Source file: `{DATA_PATH}`")

if df_tcc.empty:
    st.warning("No data for the selected ticker/cyear/cname.")
    st.stop()

# --- Shared date range slider ---
min_dt = pd.to_datetime(df_tcc["datetime"].min())
max_dt = pd.to_datetime(df_tcc["datetime"].max())
start_dt, end_dt = st.slider(
    "Date range",
    min_value=min_dt.to_pydatetime(),
    max_value=max_dt.to_pydatetime(),
    value=(min_dt.to_pydatetime(), max_dt.to_pydatetime()),
    format="YYYY-MM-DD",
)

# Windowed data (shared)
mask = (df_tcc["datetime"] >= pd.Timestamp(start_dt)) & (df_tcc["datetime"] <= pd.Timestamp(end_dt))
df_win = df_tcc.loc[mask].sort_values("datetime").copy()

# --- KPI row ---
left, mid, right = st.columns(3)
with left:
    st.metric("Rows in window", value=len(df_win))
with mid:
    st.metric("Date range", value=f"{pd.to_datetime(start_dt).date()} → {pd.to_datetime(end_dt).date()}")
with right:
    st.metric("Ticker / cyear / cname", value=f"{sel_ticker} / {sel_cyear} / {sel_cname}")

# =========================
# Chart 1: Settle + selected MAs/EMAs (lines)
# =========================
series1 = [BASE_SERIES] + show_series_1
avail1 = [s for s in series1 if s in df_win.columns]
df_long1 = df_win.melt(
    id_vars=["datetime","ticker","cyear","cname"],
    value_vars=avail1,
    var_name="series",
    value_name="value",
).dropna(subset=["value"])

st.subheader("Chart 1 — Price & Averages")
if df_long1.empty:
    st.info("Nothing to plot for Chart 1 with current selections.")
else:
    c1 = alt.Chart(df_long1).encode(
        x=alt.X("datetime:T", title="Date"),
        y=alt.Y("value:Q", title="Price"),
        color=alt.Color("series:N", title="Series"),
        tooltip=[
            alt.Tooltip("datetime:T", title="Date"),
            alt.Tooltip("series:N", title="Series"),
            alt.Tooltip("value:Q", title="Value", format=",.4f"),
            alt.Tooltip("ticker:N"),
            alt.Tooltip("cyear:N", title="cyear"),
            alt.Tooltip("cname:N", title="cname"),
        ],
    )
    st.altair_chart((c1.mark_line() + c1.mark_point(size=12, opacity=0.4)).interactive(), use_container_width=True)

# =========================
# Chart 2: Volume-type variable as columns (bars)
# =========================
st.divider()
st.subheader("Chart 2 — Volume / OI (Bar)")

chart2_avail = [c for c in CHART2_VARS if c in df_win.columns]
if not chart2_avail:
    st.info("No volume-type columns present for Chart 2.")
else:
    sel_chart2 = st.selectbox("Choose variable (bar chart)", chart2_avail, index=0)
    coerce_numeric_inplace(df_win, [sel_chart2])
    df_c2 = df_win[["datetime", sel_chart2]].dropna()
    if df_c2.empty:
        st.info("No data available for the selected variable in Chart 2.")
    else:
        c2 = alt.Chart(df_c2).mark_bar().encode(
            x=alt.X("datetime:T", title="Date"),
            y=alt.Y(f"{sel_chart2}:Q", title=sel_chart2),
            tooltip=[
                alt.Tooltip("datetime:T", title="Date"),
                alt.Tooltip(f"{sel_chart2}:Q", title=sel_chart2, format=",.4f"),
            ],
        )
        st.altair_chart(c2.interactive(), use_container_width=True)

# =========================
# Chart 3: Signals (multiselect lines)
# =========================
st.divider()
st.subheader("Chart 3 — Signals (Lines)")

chart3_avail = [c for c in CHART3_VARS if c in df_win.columns]
sel_chart3 = st.multiselect(
    "Choose variables (Chart 3)",
    options=chart3_avail,
    default=[d for d in ["ma_signal","breakout_signal","momentum_signal","macd_line","macd_signal"] if d in chart3_avail],
)
if not sel_chart3:
    st.info("Select at least one variable for Chart 3.")
else:
    coerce_numeric_inplace(df_win, sel_chart3)
    df_c3 = df_win[["datetime"] + sel_chart3].copy()
    df_long3 = df_c3.melt("datetime", sel_chart3, var_name="series", value_name="value").dropna(subset=["value"])
    if df_long3.empty:
        st.info("No numeric data for the selected variables in Chart 3.")
    else:
        c3 = alt.Chart(df_long3).encode(
            x=alt.X("datetime:T", title="Date"),
            y=alt.Y("value:Q", title="Value"),
            color=alt.Color("series:N", title="Series"),
            tooltip=[
                alt.Tooltip("datetime:T", title="Date"),
                alt.Tooltip("series:N", title="Series"),
                alt.Tooltip("value:Q", title="Value", format=",.4f"),
            ],
        )
        st.altair_chart((c3.mark_line() + c3.mark_point(size=10, opacity=0.35)).interactive(), use_container_width=True)

# =========================
# Chart 4: Broader technicals (multiselect lines)
# =========================
st.divider()
st.subheader("Chart 4 — Technicals (Lines)")

chart4_avail = [c for c in CHART4_VARS if c in df_win.columns]
sel_chart4 = st.multiselect(
    "Choose variables (Chart 4)",
    options=chart4_avail,
    default=[d for d in ["adx","plus_di","minus_di","bb_upper","bb_lower","roc"] if d in chart4_avail],
)
if not sel_chart4:
    st.info("Select at least one variable for Chart 4.")
else:
    coerce_numeric_inplace(df_win, sel_chart4)
    df_c4 = df_win[["datetime"] + sel_chart4].copy()
    df_long4 = df_c4.melt("datetime", sel_chart4, var_name="series", value_name="value").dropna(subset=["value"])
    if df_long4.empty:
        st.info("No numeric data for the selected variables in Chart 4.")
    else:
        c4 = alt.Chart(df_long4).encode(
            x=alt.X("datetime:T", title="Date"),
            y=alt.Y("value:Q", title="Value"),
            color=alt.Color("series:N", title="Series"),
            tooltip=[
                alt.Tooltip("datetime:T", title="Date"),
                alt.Tooltip("series:N", title="Series"),
                alt.Tooltip("value:Q", title="Value", format=",.4f"),
            ],
        )
        st.altair_chart((c4.mark_line() + c4.mark_point(size=10, opacity=0.35)).interactive(), use_container_width=True)

# --- Optional: data previews ---
with st.expander("Show windowed data (Chart 1 columns)"):
    st.dataframe(df_win[["ticker","datetime","cyear","cname"] + [s for s in ([BASE_SERIES] + show_series_1) if s in df_win.columns]], use_container_width=True)

with st.expander("Show windowed data (Chart 2 column)"):
    if chart2_avail:
        st.dataframe(df_win[["datetime"] + [sel_chart2]], use_container_width=True)

with st.expander("Show windowed data (Chart 3 columns)"):
    if sel_chart3:
        st.dataframe(df_win[["datetime"] + sel_chart3], use_container_width=True)

with st.expander("Show windowed data (Chart 4 columns)"):
    if sel_chart4:
        st.dataframe(df_win[["datetime"] + sel_chart4], use_container_width=True)
