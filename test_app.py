import streamlit as st
import pandas as pd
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

    # 相容原始 CSV 欄位名稱（Neighborhood 或 Neighorhood）
    nb_col = 'Neighborhood' if 'Neighborhood' in outlet.columns else 'Neighorhood'

    # 4. 合併主表
    df = (
        receipts.merge(product, on='product_id', how='left')
        .merge(outlet, on='sales_outlet_id', how='left')
        .merge(dates, on='transaction_date', how='left')
    )
    df['hour'] = pd.to_datetime(df['transaction_time'], format='%H:%M:%S', errors='coerce').dt.hour
    df['line_profit'] = df['line_item_amount'] - (df['current_wholesale_price'] * df['quantity'])
    if nb_col in df.columns:
        df['Neighborhood'] = df[nb_col]

    pastry_cols = ['sales_outlet_id', nb_col] if nb_col in outlet.columns else ['sales_outlet_id']
    pastry_m = (
        pastry.merge(product[['product_id', 'product']], on='product_id', how='left')
        .merge(outlet[pastry_cols], on='sales_outlet_id', how='left')
    )
    if nb_col in pastry_m.columns:
        pastry_m['Neighborhood'] = pastry_m[nb_col]

    return df, pastry_m, targets

df, pastry_m, targets = load_and_clean()
area_col = 'Neighborhood' if 'Neighborhood' in df.columns else 'Neighorhood'

if page == "1. 資料清理與問題解決":
    st.title("一、資料分析過程：面臨問題與解決方案")

    # 組員分工表
    st.subheader("👥 團隊分工表")
    division_df = pd.DataFrame([
        {"學號": "U1331027", "姓名": "謝采嬅", "負責項目": "資料前處理、跨表合併與欄位清洗（第 1 章）"},
        {"學號": "U1231107", "姓名": "洪梓筌", "負責項目": "各門市營運績效與目標達成率分析（第 2 章）"},
        {"學號": "U1331223", "姓名": "邱楓", "負責項目": "點心存貨盤點與報廢率診斷（第 3 章）"},
        {"學號": "U1331212", "姓名": "王品涵", "負責項目": "時段毛利結構、購物籃關聯規則與 Streamlit 整合（第 4–5 章）"},
    ])
    st.dataframe(division_df, use_container_width=True, hide_index=True)

    st.divider()

    col1, col2, col3 = st.columns(3)
    col1.metric("總交易明細筆數", f"{len(df):,} 筆")
    col2.metric("總銷售金額", f"${df['line_item_amount'].sum():,.2f}")
    col3.metric("總銷售數量", f"{df['quantity'].sum():,} 件")

    st.markdown("""
### 實務面臨的 4 大資料問題與解決方案
1. **跨表日期格式不統一**：`sales receipts` 為 `YYYY-MM-DD`，`Dates` 與 `pastry inventory` 為 `M/D/YYYY` → 使用 `pd.to_datetime()` 統一轉換。
2. **數值欄位夾帶符號**：`current_retail_price` 含 `$` 與空格，`% waste` 含 `%` → 使用 `.str.replace()` 清除後轉為 `float`。
3. **欄位名稱異常與空白值**：`sales targets` 含 `'merchandise _goal'` 多餘空格；`instore_yn` 有 294 筆空白 → 統一清除空格並清洗分類。
4. **資料粒度不同**：逐筆交易 vs. 每月門市目標 → 先以 `groupby()` 彙總至門市層級再與 `sales targets` 合併。
""")
    st.subheader("合併後資料預覽")
    preview_cols = [c for c in ['transaction_date', area_col, 'product_group', 'product', 'quantity', 'line_item_amount', 'line_profit'] if c in df.columns]
    st.dataframe(df[preview_cols].head(10), use_container_width=True)

elif page == "2. 門市績效與目標達成":
    st.title("二、各門市營運績效與目標達成率")
    store_perf = (
        df.groupby(['sales_outlet_id', area_col], as_index=False)
        .agg(
            總銷量=('quantity', 'sum'),
            總營收=('line_item_amount', 'sum'),
            總毛利=('line_profit', 'sum')
        )
    )
    if 'sales_outlet_id' in targets.columns and 'total_goal' in targets.columns:
        target_by_store = targets.groupby('sales_outlet_id', as_index=False)['total_goal'].sum()
        store_perf = store_perf.merge(target_by_store, on='sales_outlet_id', how='left')
        store_perf['達成率(%)'] = (store_perf['總銷量'] / store_perf['total_goal'] * 100).round(2)

    st.dataframe(store_perf, use_container_width=True)
    if '達成率(%)' in store_perf.columns:
        st.bar_chart(store_perf.set_index(area_col)['達成率(%)'])

elif page == "3. 點心報廢率診斷":
    st.title("三、點心存貨與報廢率診斷")
    st.error("⚠️ 警訊：3 間門市點心平均報廢率高達 57%–63%，其中「Ginger Scone」報廢率高達 71.91%！")
    pastry_prod = (
        pastry_m.groupby('product', as_index=False)
        .agg(
            備貨量=('start_of_day', 'sum'),
            銷售量=('quantity_sold', 'sum'),
            報廢量=('waste', 'sum')
        )
    )
    pastry_prod['報廢率(%)'] = (pastry_prod['報廢量'] / pastry_prod['備貨量'] * 100).round(2)
    pastry_prod = pastry_prod.sort_values('報廢率(%)', ascending=False)

    st.dataframe(pastry_prod, use_container_width=True)
    st.bar_chart(pastry_prod.set_index('product')['報廢率(%)'])

elif page == "4. 時段與產品毛利":
    st.title("四、尖峰時段與產品毛利結構")
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("每小時營收趨勢（07:00–10:00 為黃金尖峰）")
        hourly = df.groupby('hour')['line_item_amount'].sum()
        st.line_chart(hourly)
    with col2:
        st.subheader("各產品群營收與毛利率")
        pg = (
            df.groupby('product_group')
            .agg(營收=('line_item_amount', 'sum'), 毛利=('line_profit', 'sum'))
        )
        pg['毛利率(%)'] = (pg['毛利'] / pg['營收'] * 100).round(2)
        st.dataframe(pg.sort_values('營收', ascending=False), use_container_width=True)

elif page == "5. 關聯規則與營運建議":
    st.title("五、購物籃關聯規則與營運改善建議")
    df['basket_id'] = (
        df['transaction_date'].astype(str) + "_"
        + df['sales_outlet_id'].astype(str) + "_"
        + df['transaction_id'].astype(str)
    )
    baskets = df.groupby('basket_id')['product_category'].apply(lambda x: sorted(set(x.dropna())))
    N = len(baskets)
    item_counts, pair_counts = Counter(), Counter()
    for b in baskets:
        for item in b:
            item_counts[item] += 1
        for pair in combinations(b, 2):
            pair_counts[pair] += 1

    rules = []
    for (a, b), c in pair_counts.items():
        sup = c / N
        if sup >= 0.01:
            rules.append([a, b, round(sup, 4), round(c / item_counts[a], 4), round((c / item_counts[a]) / (item_counts[b] / N), 2)])
            rules.append([b, a, round(sup, 4), round(c / item_counts[b], 4), round((c / item_counts[b]) / (item_counts[a] / N), 2)])

    rules_df = pd.DataFrame(
        rules,
        columns=['前項', '後項', '支持度 (Support)', '信賴度 (Confidence)', '提升度 (Lift)']
    ).sort_values('提升度 (Lift)', ascending=False)
    st.dataframe(rules_df.head(6), use_container_width=True)

    st.markdown("""
### 具體營運改善建議
1. **大幅調降高報廢點心備貨量**：優先將 **Ginger Scone** 每日備貨量下修 40%–50%，其餘 4 款點心下修 30%，並於打烊前 2 小時推惜食折扣。
2. **強化「飲品 + 點心」套餐組合**：針對目標未達標的 **Lower Manhattan (96.12%)** 與食物類缺口，在 07:00–10:00 尖峰時段推出「咖啡 + 司康/可頌」加購價，同時解決食物未達標與點心高報廢雙重問題。
3. **善用高毛利加購品與會員經營**：`Add-ons` 毛利率高達 **94.99%** 且 `Flavours → Coffee` 提升度達 **1.99**，可作為點單加購話術主力；同時針對佔比 **50.17%** 的非會員散客推首購集點，提升回購率。
""")
