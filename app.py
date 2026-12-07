import streamlit as st
import pandas as pd
import altair as alt
from itertools import combinations
from collections import Counter

st.set_page_config(page_title="營運決策與大數據期末報告", layout="wide")

# 避免主標題被 Streamlit 頂部工具列遮擋
st.markdown("""
    <style>
        .block-container {
            padding-top: 2.5rem;
        }
    </style>
""", unsafe_allow_html=True)

# 側邊欄
st.sidebar.title("☕ 連鎖咖啡營運決策分析")
st.sidebar.markdown("""
**組員名單：**
- U1331027 謝采嬅
- U1231107 洪梓筌
- U1331223 邱楓
- U1331212 王品涵
""")
page = st.sidebar.radio(
    "報告章節導覽",
    [
        "1. 資料清理與問題解決",
        "2. 門市績效與目標達成",
        "3. 點心報廢率診斷",
        "4. 時段與產品毛利",
        "5. 關聯規則與營運建議"
    ]
)

@st.cache_data
def load_and_clean():
    dates = pd.read_csv("Dates.csv")
    pastry = pd.read_csv("pastry inventory.csv")
    product = pd.read_csv("product.csv")
    receipts = pd.read_csv("sales receipts.csv")
    targets = pd.read_csv("sales targets.csv")
    outlet = pd.read_csv("sales_outlet.csv")

    # 1. 統一日期格式
    receipts['transaction_date'] = pd.to_datetime(receipts['transaction_date'])
    dates['transaction_date'] = pd.to_datetime(dates['transaction_date'])
    pastry['transaction_date'] = pd.to_datetime(pastry['transaction_date'])

    # 2. 清理價格與百分比符號
    product['retail_price'] = (
        product['current_retail_price']
        .astype(str)
        .str.replace('$', '', regex=False)
        .str.strip()
        .astype(float)
    )
    pastry['waste_pct'] = (
        pastry['% waste']
        .astype(str)
        .str.replace('%', '', regex=False)
        .str.strip()
        .astype(float)
    )

    # 3. 修正欄位空格與補齊空白分類
    targets.columns = targets.columns.str.replace(' ', '', regex=False)
    outlet.columns = outlet.columns.str.replace(' ', '', regex=False)
    if 'instore_yn' in receipts.columns:
        receipts['instore_yn'] = (
            receipts['instore_yn']
            .fillna('Unknown')
            .astype(str)
            .str.strip()
            .replace({'': 'Unknown', 'nan': 'Unknown'})
        )

    # 4. 合併主表
    df = (
        receipts.merge(product, on='product_id', how='left')
        .merge(outlet, on='sales_outlet_id', how='left')
        .merge(dates, on='transaction_date', how='left')
    )
    df['hour'] = pd.to_datetime(df['transaction_time'], format='%H:%M:%S', errors='coerce').dt.hour
    df['line_profit'] = df['line_item_amount'] - (df['current_wholesale_price'] * df['quantity'])

    # 識別 Neighborhood 欄位名稱（相容原始拼字 Neighborhood）
    nb_col = 'Neighborhood' if 'Neighborhood' in outlet.columns else 'Neighborhood'
    df = df.rename(columns={nb_col: 'Neighborhood'})

    pastry_m = (
        pastry.merge(product[['product_id', 'product']], on='product_id', how='left')
        .merge(outlet[['sales_outlet_id', nb_col]].rename(columns={nb_col: 'Neighborhood'}), on='sales_outlet_id', how='left')
    )
    return df, pastry_m, targets

df, pastry_m, targets = load_and_clean()

# ==========================================
# 1. 資料清理與問題解決
# ==========================================
if page == "1. 資料清理與問題解決":
    st.title("一、資料分析過程：面臨問題與解決方案")
    date_min = df['transaction_date'].min().strftime('%Y-%m-%d')
    date_max = df['transaction_date'].max().strftime('%Y-%m-%d')
    st.caption(f"資料涵蓋期間：{date_min} 至 {date_max}")

    col1, col2, col3 = st.columns(3)
    col1.metric("總交易明細筆數", f"{len(df):,} 筆")
    col2.metric("總銷售金額", f"${df['line_item_amount'].sum():,.2f}")
    col3.metric("總銷售數量", f"{df['quantity'].sum():,} 件")

    st.markdown("""
### 實務面臨的 4 大資料問題與解決方案
1. **跨表日期格式不統一**：`sales receipts` 為 `YYYY-MM-DD`，`Dates` 與 `pastry inventory` 為 `M/D/YYYY` → 使用 `pd.to_datetime()` 統一轉換。
2. **數值位元欄夾帶符號**：`current_retail_price` 含 `$` 與空格，`% waste` 含 `%` → 使用 `.str.replace()` 清除後轉為 `float`。
3. **欄位名稱異常與空白值**：`sales targets` 含 `'merchandise _goal'` 多餘空格，`instore_yn` 含空白值 → 統一清除欄位空格並將遺漏值歸類為 `'Unknown'`。
4. **資料粒度不同**：逐筆交易明細 vs. 門市業績目標 → 先以 `groupby()` 彙總至門市層級，並確保 `sales targets` 依門市彙總後再進行合併。
""")
