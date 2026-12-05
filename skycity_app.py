"""SkyCity Auckland Restaurants & Bars - Order Channel Performance Dashboard.

Run:  python -m streamlit run skycity_app.py
Needs: streamlit, pandas, numpy, plotly
Data:  keep SkyCity_Auckland_Restaurants___Bars.csv in the same folder (it loads by itself),
       or upload another file with the same columns in the sidebar.
"""
import io
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="SkyCity Order Channel Dashboard", layout="wide")

CH = ["In-Store", "Uber Eats", "DoorDash", "Self-Delivery"]
DELIV = CH[1:]
COL = {"In-Store": "#2a6f97", "Uber Eats": "#06a77d", "DoorDash": "#d9480f",
       "Self-Delivery": "#7b5ea7", "Delivery (all)": "#9aa5b1"}
ORD = {"In-Store": "o_in", "Uber Eats": "o_ue", "DoorDash": "o_dd", "Self-Delivery": "o_sd"}
REV = {"In-Store": "r_in", "Uber Eats": "r_ue", "DoorDash": "r_dd", "Self-Delivery": "r_sd"}
NP = {"In-Store": "n_in", "Uber Eats": "n_ue", "DoorDash": "n_dd", "Self-Delivery": "n_sd"}
NAMES = {
    "In-Store": (["InStoreOrders", "InStoreOrdersCount"], "InStoreRevenue", "InStoreNetProfit"),
    "Uber Eats": (["UberEatsOrders", "UberEatsOrdersCount"], "UberEatsRevenue", "UberEatsNetProfit"),
    "DoorDash": (["DoorDashOrders", "DoorDashOrdersCount"], "DoorDashRevenue", "DoorDashNetProfit"),
    "Self-Delivery": (["SelfDeliveryOrders", "SelfDeliveryOrdersCount"], "SelfDeliveryRevenue",
                      "SelfDeliveryNetProfit"),
}
DEFAULT = Path(__file__).with_name("SkyCity_Auckland_Restaurants___Bars.csv")


@st.cache_data
def read_csv_bytes(data: bytes):
    return pd.read_csv(io.BytesIO(data))


def first_present(df, names):
    for n in names:
        if n in df.columns:
            return n
    return None


def prepare(raw):
    d = pd.DataFrame(index=raw.index)
    missing = []
    for ch in CH:
        oc, rc, pc = NAMES[ch]
        c = first_present(raw, oc)
        if c is None:
            missing.append(oc[0])
        else:
            d[ORD[ch]] = pd.to_numeric(raw[c], errors="coerce")
        if rc in raw.columns:
            d[REV[ch]] = pd.to_numeric(raw[rc], errors="coerce")
        if pc in raw.columns:
            d[NP[ch]] = pd.to_numeric(raw[pc], errors="coerce")
    for need in ("Subregion", "CuisineType", "Segment"):
        if need in raw.columns:
            d[need] = raw[need].astype(str)
        else:
            missing.append(need)
    if missing:
        return None, missing
    d["Restaurant"] = raw["RestaurantName"].astype(str) if "RestaurantName" in raw.columns else raw.index.astype(str)
    d = d.dropna(subset=[ORD[c] for c in CH])
    o = d[[ORD[c] for c in CH]]
    d["Total"] = o.sum(axis=1)
    d = d[d["Total"] > 0]
    o = d[[ORD[c] for c in CH]]
    d["Delivery"] = d[[ORD[c] for c in DELIV]].sum(axis=1)
    d["Apps"] = d[ORD["Uber Eats"]] + d[ORD["DoorDash"]]
    d["AppsPct"] = d["Apps"] / d["Total"] * 100
    d["OnePlatformPct"] = d[[ORD["Uber Eats"], ORD["DoorDash"]]].max(axis=1) / d["Total"] * 100
    d["InStorePct"] = d[ORD["In-Store"]] / d["Total"] * 100
    p = o.div(d["Total"], axis=0).clip(lower=1e-12)
    d["Diversity"] = -(p * np.log(p)).sum(axis=1) / np.log(4)
    return d, []


def mix(d, by, mode):
    g = d.groupby(by)[[ORD[c] for c in CH] + ["Total", "Delivery"]].sum()
    if mode == "All channels":
        return pd.DataFrame({c: g[ORD[c]] / g["Total"] * 100 for c in CH})
    if mode == "Delivery only":
        return pd.DataFrame({c: g[ORD[c]] / g["Delivery"] * 100 for c in DELIV})
    return pd.DataFrame({"In-Store": g[ORD["In-Store"]] / g["Total"] * 100,
                         "Delivery (all)": g["Delivery"] / g["Total"] * 100})


def stacked(out, title, label):
    out = out.copy()
    out.index.name = label
    long = out.reset_index().melt(id_vars=label, var_name="Channel", value_name="Share (%)")
    fig = px.bar(long, x="Share (%)", y=label, color="Channel", orientation="h", color_discrete_map=COL,
                 title=title, text_auto=".0f")
    fig.update_layout(legend_title_text="")
    return fig


st.sidebar.header("1. Data")
up = st.sidebar.file_uploader("Upload a file (optional)", type=["csv"])
if up is not None:
    raw = read_csv_bytes(up.getvalue())
    src_name = up.name
elif DEFAULT.exists():
    raw = read_csv_bytes(DEFAULT.read_bytes())
    src_name = DEFAULT.name
else:
    st.title("SkyCity Order Channel Dashboard")
    st.info("Upload the SkyCity restaurants CSV in the sidebar to begin.")
    st.stop()

data, missing = prepare(raw)
if data is None:
    st.error("These columns are missing from the file: " + ", ".join(missing))
    st.stop()

st.sidebar.header("2. Filters")
sub_all = sorted(data["Subregion"].unique())
cui_all = sorted(data["CuisineType"].unique())
seg_all = sorted(data["Segment"].unique())
subs = st.sidebar.multiselect("Subregion", sub_all, default=sub_all)
cuis = st.sidebar.multiselect("Cuisine", cui_all, default=cui_all)
segs = st.sidebar.multiselect("Segment", seg_all, default=seg_all)
mode = st.sidebar.radio("Channels to show", ["All channels", "Delivery only", "In-Store only"])
d = data[data["Subregion"].isin(subs) & data["CuisineType"].isin(cuis) & data["Segment"].isin(segs)]
if d.empty:
    st.warning("No restaurants match these filters.")
    st.stop()

st.title("SkyCity Auckland: Order Channel Performance")
st.caption(f"{src_name} | {len(d):,} of {len(data):,} restaurants after filters. Shares are worked out from total orders, so bigger restaurants count for more.")

tabs = st.tabs(["Channel Mix", "Subregions", "Cuisine & Segment", "Dependency Risk", "Profit View", "Data Checks"])

with tabs[0]:
    tot = d[[ORD[c] for c in CH]].sum()
    total_orders = tot.sum()
    apps_share = (tot[ORD["Uber Eats"]] + tot[ORD["DoorDash"]]) / total_orders * 100
    c = st.columns(4)
    c[0].metric("Restaurants", f"{len(d):,}")
    c[1].metric("Orders per month", f"{total_orders:,.0f}")
    c[2].metric("Delivery share of orders", f"{(1 - tot[ORD['In-Store']] / total_orders) * 100:.1f}%")
    c[3].metric("Uber Eats + DoorDash share", f"{apps_share:.1f}%")
    if all(NP[ch] in d for ch in CH):
        npt = d[[NP[ch] for ch in CH]].sum()
        apps_profit = (npt[NP["Uber Eats"]] + npt[NP["DoorDash"]]) / npt.sum() * 100
        st.info(f"Uber Eats and DoorDash bring **{apps_share:.0f}%** of orders but only **{apps_profit:.0f}%** of net profit (see the Profit View tab).")
    m = mix(d, lambda x: "All restaurants", mode).iloc[0]
    if mode == "In-Store only":
        vol = pd.Series({"In-Store": tot[ORD["In-Store"]], "Delivery (all)": tot[[ORD[c] for c in DELIV]].sum()})
    elif mode == "Delivery only":
        vol = pd.Series({c: tot[ORD[c]] for c in DELIV})
    else:
        vol = pd.Series({c: tot[ORD[c]] for c in CH})
    a, b = st.columns(2)
    volf = vol.reset_index(); volf.columns = ["Channel", "Orders"]
    a.plotly_chart(px.bar(volf, x="Channel", y="Orders", color="Channel", color_discrete_map=COL, title="Total orders by channel", text_auto=",.0f"), use_container_width=True)
    mf = m.reset_index(); mf.columns = ["Channel", "Share"]
    b.plotly_chart(px.pie(mf, names="Channel", values="Share", hole=0.5, color="Channel", color_discrete_map=COL, title="Share of orders"), use_container_width=True)
    rank = volf.assign(**{"Share (%)": m.values.round(1)}).sort_values("Orders", ascending=False)
    rank.insert(0, "Rank", range(1, len(rank) + 1))
    st.dataframe(rank, hide_index=True, use_container_width=True)
    st.subheader("How the channel share differs between restaurants")
    shares = pd.DataFrame({ch: d[ORD[ch]] / d["Total"] * 100 for ch in CH})
    if mode == "Delivery only":
        shares = pd.DataFrame({ch: d[ORD[ch]] / d["Delivery"] * 100 for ch in DELIV})
    elif mode == "In-Store only":
        shares = pd.DataFrame({"In-Store": d["InStorePct"]})
    long = shares.melt(var_name="Channel", value_name="Share of the restaurant's orders (%)")
    st.plotly_chart(px.box(long, x="Channel", y="Share of the restaurant's orders (%)", color="Channel", color_discrete_map=COL), use_container_width=True)
    with st.expander("How each number is calculated"):
        st.markdown("- **Channel Order Share:** orders in a channel divided by all orders.\n- **Aggregator Dependence Index:** Uber Eats + DoorDash orders divided by all of a restaurant's orders.\n- **In-Store Reliance Ratio:** walk-in orders divided by all of a restaurant's orders.\n- **Channel Diversification Score:** from 0 to 1. 1 means orders are spread evenly over the four channels.\n- **Subregion Channel Dominance:** the channel with the most orders in each subregion.")

with tabs[1]:
    hm = mix(d, "Subregion", mode)
    fig = px.imshow(hm.round(1), text_auto=True, aspect="auto", color_continuous_scale="Blues", labels=dict(color="% of orders", x="Channel", y="Subregion"), title="Channel share by subregion (%)")
    st.plotly_chart(fig, use_container_width=True)
    spread = (hm.max() - hm.min()).max()
    st.info(f"The biggest difference between subregions is {spread:.1f} percentage points.")
    allm = mix(d, "Subregion", "All channels")
    dom = []
    for s, row in allm.iterrows():
        r = row.sort_values(ascending=False)
        dom.append({"Subregion": s, "Top channel": r.index[0], "Its share (%)": round(r.iloc[0], 1), "Second channel": r.index[1], "Lead over second (points)": round(r.iloc[0] - r.iloc[1], 1)})
    st.subheader("Subregion Channel Dominance")
    st.dataframe(pd.DataFrame(dom), hide_index=True, use_container_width=True)
    st.subheader("City centre vs suburbs")
    urban = {"CBD", "Central Auckland"}
    dd = d.assign(Area=np.where(d["Subregion"].isin(urban), "City centre (CBD)", "Suburbs"))
    if dd["Area"].nunique() == 2:
        um = mix(dd, "Area", mode)
        st.plotly_chart(stacked(um, "Channel share: city centre vs suburbs (%)", "Area"), use_container_width=True)
    else:
        st.caption("Select both the CBD and at least one suburb to compare them.")

with tabs[2]:
    cm = mix(d, "CuisineType", mode)
    if mode == "All channels": cm = cm.loc[(100 - cm["In-Store"]).sort_values().index]
    st.plotly_chart(stacked(cm, "Channel mix by cuisine (%)", "Cuisine"), use_container_width=True)
    sm = mix(d, "Segment", mode)
    st.plotly_chart(stacked(sm, "Channel mix by business segment (%)", "Segment"), use_container_width=True)
    st.subheader("Which cuisines depend most on delivery apps?")
    g = d.groupby("CuisineType").agg(Restaurants=("Total", "size"), Orders=("Total", "sum"), Apps=("Apps", "sum"))
    g["Delivery apps share of orders (%)"] = (g["Apps"] / g["Orders"] * 100).round(1)
    st.dataframe(g.drop(columns="Apps").sort_values("Delivery apps share of orders (%)", ascending=False), use_container_width=True)

with tabs[3]:
    st.write("A restaurant is **at risk** when too many of its orders come through delivery apps.")
    c1, c2 = st.columns(2)
    rule = c1.radio("Count which orders?", ["One app alone (Uber Eats or DoorDash)", "Both apps together (Uber Eats + DoorDash)"])
    thr = c2.slider("At-risk line (% of the restaurant's orders)", 30, 90, 70, 5)
    metric = "OnePlatformPct" if rule.startswith("One") else "AppsPct"
    r = d.assign(Level=np.where(d[metric] >= thr, "High risk", np.where(d[metric] >= thr - 15, "Watch", "Balanced")))
    nflag = int((r["Level"] == "High risk").sum())
    c = st.columns(4)
    c[0].metric("High-risk restaurants", f"{nflag:,}", f"{nflag / len(r) * 100:.1f}% of {len(r):,}", delta_color="off")
    c[1].metric("Highest value in the group", f"{d[metric].max():.1f}%")
    c[2].metric("Average dependence on apps", f"{d['AppsPct'].mean():.1f}%")
    c[3].metric("Average diversification score", f"{d['Diversity'].mean():.2f}")
    a, b = st.columns(2)
    fig = px.histogram(r, x=metric, nbins=40, color="Level", color_discrete_map={"Balanced": "#06a77d", "Watch": "#f2b134", "High risk": "#d62828"}, title="How many restaurants at each level of app dependence")
    fig.add_vline(x=thr, line_dash="dash", line_color="red")
    a.plotly_chart(fig, use_container_width=True)
    lv = r["Level"].value_counts().reindex(["Balanced", "Watch", "High risk"]).fillna(0).reset_index(); lv.columns = ["Level", "Restaurants"]
    b.plotly_chart(px.bar(lv, x="Level", y="Restaurants", color="Level", text_auto=True, color_discrete_map={"Balanced": "#06a77d", "Watch": "#f2b134", "High risk": "#d62828"}, title="Risk levels"), use_container_width=True)
    for dim, label in (("Segment", "business segment"), ("CuisineType", "cuisine"), ("Subregion", "subregion")):
        gg = (r.assign(Flag=(r["Level"] == "High risk")).groupby(dim)["Flag"].mean() * 100).round(1).sort_values(ascending=False).reset_index(); gg.columns = [dim, "% high risk"]
        st.plotly_chart(px.bar(gg, x=dim, y="% high risk", title=f"Share of high-risk restaurants by {label}", text_auto=True), use_container_width=True)
    st.subheader("Restaurants at risk")
    tbl = r[r["Level"] == "High risk"].sort_values(metric, ascending=False)
    if tbl.empty:
        st.caption("None with the current settings.")
    else:
        show = pd.DataFrame({"Restaurant": tbl["Restaurant"], "Subregion": tbl["Subregion"], "Cuisine": tbl["CuisineType"], "Segment": tbl["Segment"], "Orders per month": tbl["Total"].astype(int), "Uber Eats (%)": (tbl[ORD["Uber Eats"]] / tbl["Total"] * 100).round(1), "DoorDash (%)": (tbl[ORD["DoorDash"]] / tbl["Total"] * 100).round(1), "Both apps (%)": tbl["AppsPct"].round(1)})
        st.dataframe(show.head(200), hide_index=True, use_container_width=True)
    st.subheader("Is the channel mix spread out? (Diversification Score)")
    st.plotly_chart(px.histogram(d, x="Diversity", nbins=40, title="Diversification score of each restaurant", labels={"Diversity": "0 = all orders in one channel, 1 = evenly spread"}), use_container_width=True)

with tabs[4]:
    if not all(REV[ch] in d and NP[ch] in d for ch in CH):
        st.info("Revenue and net profit columns are needed for this tab.")
    else:
        o = d[[ORD[c] for c in CH]].sum().values
        rv = d[[REV[c] for c in CH]].sum().values
        pf = d[[NP[c] for c in CH]].sum().values
        cmp_ = pd.DataFrame({"Channel": CH, "Share of orders": o / o.sum() * 100, "Share of revenue": rv / rv.sum() * 100, "Share of net profit": pf / pf.sum() * 100})
        long = cmp_.melt(id_vars="Channel", var_name="Measure", value_name="Share (%)")
        st.plotly_chart(px.bar(long, x="Channel", y="Share (%)", color="Measure", barmode="group", text_auto=".0f", title="Orders vs revenue vs profit, by channel"), use_container_width=True)
        t = pd.DataFrame({"Channel": CH, "Revenue ($)": rv.round(0), "Net profit ($)": pf.round(0), "Profit margin (%)": (pf / rv * 100).round(1), "Restaurants losing money (%)": [round((d[NP[c]] < 0).mean() * 100, 1) for c in CH]})
        st.dataframe(t, hide_index=True, use_container_width=True)

with tabs[5]:
    st.write("Checks from step 1 of the project plan, run on the whole file (filters do not change these).")
    rows = []
    tot_all = data[[ORD[c] for c in CH]].sum(axis=1)
    if "MonthlyOrders" in raw.columns:
        mo = pd.to_numeric(raw.loc[data.index, "MonthlyOrders"], errors="coerce")
        ok = (tot_all == mo).mean() * 100
        rows.append(("Channel orders add up to MonthlyOrders", "Pass" if ok == 100 else "Check", f"{ok:.1f}% of restaurants match"))
    if {"UE_share", "DD_share", "SD_share"} <= set(raw.columns):
        s = raw.loc[data.index, ["UE_share", "DD_share", "SD_share"]].sum(axis=1)
        rows.append(("Delivery shares (UE + DD + SD) add up to 100%", "Pass" if ((s - 1).abs() < 0.01).all() else "Check", f"range {s.min():.3f} to {s.max():.3f}"))
    if "InStoreShare" in raw.columns:
        real = data[ORD["In-Store"]] / data["Total"]
        bad = ((raw.loc[data.index, "InStoreShare"] - real).abs() > 0.01).sum()
        rows.append(("InStoreShare column equals in-store orders / all orders", "Check" if bad else "Pass", f"{bad:,} restaurants differ"))
    if "AOV" in raw.columns and REV["In-Store"] in data:
        aov = pd.to_numeric(raw.loc[data.index, "AOV"], errors="coerce")
        gaps = [((data[ORD[c]] * aov - data[REV[c]]).abs() / data[REV[c]].replace(0, np.nan)).max() for c in CH if REV[c] in data]
        err = max(gaps)
        rows.append(("Revenue = orders x average order value", "Pass" if err < 0.01 else "Check", f"largest gap {err * 100:.2f}%"))
    q1, q3 = data["Total"].quantile([.25, .75])
    iqr = q3 - q1
    out = ((data["Total"] < q1 - 1.5 * iqr) | (data["Total"] > q3 + 1.5 * iqr)).sum()
    rows.append(("Unusually large or small restaurants (orders, IQR rule)", "Pass" if out == 0 else "Note", f"{out:,} outliers"))
    for ch in CH:
        if NP[ch] in data:
            n = int((data[NP[ch]] < 0).sum())
            if n:
                rows.append((f"{ch}: restaurants with negative net profit", "Note", f"{n:,} restaurants"))
    rows.append(("Missing values in the file", "Pass" if raw.isna().sum().sum() == 0 else "Check", f"{int(raw.isna().sum().sum()):,} missing; {int(raw.duplicated().sum()):,} duplicate rows"))
    st.dataframe(pd.DataFrame(rows, columns=["Check", "Result", "Detail"]), hide_index=True, use_container_width=True)
