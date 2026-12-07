import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="Service Booking Insights", page_icon="📊", layout="wide")
DATA = Path(__file__).parent

st.markdown("""
<style>
.stApp {background:#0b1220;color:#f8fafc}
[data-testid="stSidebar"] {background:#111c30}
h1,h2,h3,p,label {color:#f8fafc !important}
[data-testid="stMetric"] {background:#172840;border:1px solid #304765;border-radius:12px;padding:14px;min-height:105px}
[data-testid="stMetricLabel"] p {color:#cbd5e1 !important}
[data-testid="stMetricValue"] {color:#fff !important}
.block-container {padding-top:2rem;max-width:1600px}
</style>
""", unsafe_allow_html=True)

@st.cache_data
def load_data():
    b = pd.read_csv(DATA / "bookings_cleaned.csv")
    c = pd.read_csv(DATA / "customers_cleaned.csv")
    p = pd.read_csv(DATA / "payments_cleaned.csv")
    for frame, col in [(b,"booked_at"),(b,"scheduled_for"),(c,"signup_date"),(p,"paid_at")]:
        frame[col] = pd.to_datetime(frame[col], errors="coerce")
    for col in ["status","area","channel"]:
        b[col] = b[col].astype("string").str.strip()
    p["method"] = p["method"].astype("string").str.strip().str.title()
    b["status"] = b["status"].str.lower().replace({
        "in progress":"in progress", "no show":"no-show", "no-show":"no-show"
    }).str.title().replace({"No-Show":"No-show"})
    b["area"] = b["area"].str.title()
    b["channel"] = b["channel"].str.title()
    customer_info = c[["customer_id","gender","city","preferred_language"]]
    d = b.merge(customer_info, on="customer_id", how="left")
    d = d.merge(p, on="booking_id", how="left", suffixes=("","_payment"))
    d["amount_pkr"] = pd.to_numeric(d["amount_pkr"], errors="coerce").fillna(0)
    d["is_flagged_fraud"] = pd.to_numeric(d["is_flagged_fraud"], errors="coerce").fillna(0)
    return b,c,p,d

try:
    bookings, customers, payments, df = load_data()
except Exception as e:
    st.error("CSV files load nahi ho sakin. Teeno CSV files app.py ke same folder mein honi chahiye.")
    st.exception(e)
    st.stop()

st.title("📊 Service Booking Insights Dashboard")
st.caption("Bookings • Customers • Payments | Interactive business overview")

st.sidebar.title("Dashboard Filters")
areas = sorted(df.area.dropna().unique().tolist())
statuses = sorted(df.status.dropna().unique().tolist())
channels = sorted(df.channel.dropna().unique().tolist())
sel_areas = st.sidebar.multiselect("Area", areas, default=areas)
sel_status = st.sidebar.multiselect("Booking Status", statuses, default=statuses)
sel_channels = st.sidebar.multiselect("Booking Channel", channels, default=channels)
dates = df.booked_at.dropna()
date_range = None
if not dates.empty:
    date_range = st.sidebar.date_input("Booking Date Range",
        value=(dates.min().date(), dates.max().date()),
        min_value=dates.min().date(), max_value=dates.max().date())

f = df[df.area.isin(sel_areas) & df.status.isin(sel_status) & df.channel.isin(sel_channels)].copy()
if date_range and len(date_range) == 2:
    f = f[f.booked_at.dt.date.between(date_range[0],date_range[1])]

bookings_n = f.booking_id.nunique()
completed_n = f.loc[f.status=="Completed","booking_id"].nunique()
revenue = f.groupby("booking_id").amount_pkr.max().sum()
customers_n = f.customer_id.nunique()
flagged_n = f.loc[f.is_flagged_fraud==1,"payment_id"].nunique()

# Two KPI rows avoid squeezing and clipping the cards on narrower screens.
r1 = st.columns(3)
r1[0].metric("Total Bookings",f"{bookings_n:,}")
r1[1].metric("Completed Bookings",f"{completed_n:,}")
r1[2].metric("Paid Revenue",f"PKR {revenue:,.0f}")
r2 = st.columns(2)
r2[0].metric("Unique Customers",f"{customers_n:,}")
r2[1].metric("Flagged Payments",f"{flagged_n:,}")

def style(fig,height=370):
    fig.update_layout(template="plotly_dark",height=height,
        paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e5e7eb",size=12),
        margin=dict(l=20,r=20,t=30,b=65),
        legend=dict(font=dict(color="#e5e7eb"),title_text=""))
    return fig

st.divider()
a,b = st.columns(2,gap="large")
with a:
    st.subheader("Booking Status")
    x=f.groupby("status").booking_id.nunique().reset_index(name="Bookings")
    if not x.empty:
        fig=px.pie(x,names="status",values="Bookings",hole=.55,
                   color_discrete_sequence=px.colors.qualitative.Safe)
        fig.update_traces(textposition="inside",textinfo="percent")
        fig.update_layout(legend=dict(orientation="h",y=-.15))
        st.plotly_chart(style(fig,390),use_container_width=True)
    else: st.info("No data for selected filters.")
with b:
    st.subheader("Bookings Over Time")
    x=f.dropna(subset=["booked_at"]).copy()
    if not x.empty:
        x["Month"]=x.booked_at.dt.to_period("M").astype(str)
        x=x.groupby("Month").booking_id.nunique().reset_index(name="Bookings")
        fig=px.line(x,x="Month",y="Bookings",markers=True)
        fig.update_traces(line=dict(width=3),marker=dict(size=7),showlegend=False)
        fig.update_xaxes(tickangle=-35,title=None,automargin=True)
        fig.update_yaxes(title="Number of bookings",rangemode="tozero")
        st.plotly_chart(style(fig,390),use_container_width=True)
    else: st.info("No date data for selected filters.")

a,b=st.columns(2,gap="large")
with a:
    st.subheader("Paid Revenue by Area")
    x=f.groupby("area").amount_pkr.sum().sort_values(ascending=False).reset_index()
    if not x.empty:
        fig=px.bar(x,x="area",y="amount_pkr",color_discrete_sequence=["#38bdf8"],
                   labels={"amount_pkr":"Paid Revenue (PKR)"})
        fig.update_xaxes(tickangle=-35,title=None,automargin=True)
        st.plotly_chart(style(fig),use_container_width=True)
    else: st.info("No revenue data for selected filters.")
with b:
    st.subheader("Payment Methods")
    x=f.groupby("method").payment_id.nunique().reset_index(name="Transactions")
    if not x.empty:
        fig=px.bar(x,x="method",y="Transactions",color_discrete_sequence=["#a78bfa"])
        fig.update_xaxes(tickangle=-25,title=None,automargin=True)
        st.plotly_chart(style(fig),use_container_width=True)
    else: st.info("No payment data for selected filters.")

a,b=st.columns(2,gap="large")
with a:
    st.subheader("Bookings by Channel")
    x=f.groupby("channel").booking_id.nunique().reset_index(name="Bookings")
    if not x.empty:
        fig=px.bar(x,x="channel",y="Bookings",color_discrete_sequence=["#34d399"])
        fig.update_xaxes(title=None,automargin=True)
        st.plotly_chart(style(fig,350),use_container_width=True)
    else: st.info("No channel data for selected filters.")
with b:
    st.subheader("Customer Language Preference")
    x=f.groupby("preferred_language").customer_id.nunique().reset_index(name="Customers")
    if not x.empty:
        fig=px.pie(x,names="preferred_language",values="Customers",hole=.45,
                   color_discrete_sequence=px.colors.qualitative.Pastel)
        fig.update_traces(textposition="inside",textinfo="percent")
        fig.update_layout(legend=dict(orientation="h",y=-.15))
        st.plotly_chart(style(fig,350),use_container_width=True)
    else: st.info("No customer preference data for selected filters.")

st.divider()
st.subheader("Filtered Booking Records")
cols=["booking_id","area","service_id","booked_at","scheduled_for","status",
      "quoted_price_pkr","channel","method","amount_pkr","is_flagged_fraud"]
cols=[col for col in cols if col in f.columns]
st.dataframe(f[cols].sort_values("booked_at",ascending=False),
             use_container_width=True,hide_index=True)
st.download_button("⬇️ Download Filtered Data (CSV)",
    f[cols].to_csv(index=False).encode("utf-8"),
    file_name="filtered_booking_data.csv",mime="text/csv")
st.caption("Customer names, email addresses and phone numbers are not displayed.")
