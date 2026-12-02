"""
EV Charging Records Manager - Streamlit CRUD application (DB-API 2.0)
Regular Lab Exercise-10 (Q9)

Run:  streamlit run app.py
All database work lives in db.py (separate functions, parameterized queries,
commit/rollback, closed connections). This file only builds the user interface.
"""
import math
from datetime import date, datetime, time as dtime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

import db

HERE = Path(__file__).parent
SQLITE_PATH = HERE / "ev_charging.db"
CSV_PATH = HERE / "ev_charging_data.csv"

st.set_page_config(page_title="EV Records Manager", page_icon="⚡", layout="wide",
                   initial_sidebar_state="expanded")

# ==================================================================
# Design tokens
# ==================================================================
NAVY, PRIMARY = "#0F2A5C", "#2563EB"
PALETTE = ["#2563EB", "#06B6D4", "#8B5CF6", "#F59E0B", "#10B981"]
RISK_COLORS = {"Low": "#10B981", "Medium": "#F59E0B", "High": "#EF4444"}
RISK_ICON = {"Low": "🟢 Low", "Medium": "🟡 Medium", "High": "🔴 High"}

# page name -> (icon, gradient start, gradient end, accent, subtitle)
PAGES = {
    "Dashboard":     ("📊", "#0F2A5C", "#2563EB", "#2563EB", "A live overview of the database you are connected to"),
    "Create":        ("➕", "#047857", "#34D399", "#10B981", "Add a new charging record, with validation before it is saved"),
    "Read":          ("🔎", "#1D4ED8", "#38BDF8", "#2563EB", "Search, filter, sort and browse records"),
    "Update":        ("✏️", "#B45309", "#FBBF24", "#F59E0B", "Pick a record, edit it and see exactly what changed"),
    "Delete":        ("🗑️", "#991B1B", "#F87171", "#EF4444", "Remove a record safely, with confirmation and undo"),
    "SQL Inspector": ("🧾", "#4C1D95", "#A78BFA", "#8B5CF6", "See every query that runs, and test SQL injection safely"),
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp { font-family: 'Inter', sans-serif; }
.stApp { background: #F3F6FB; color: #0F172A; }
.block-container { padding-top: 1.1rem; padding-bottom: 2rem; max-width: 1350px; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
h1, h2, h3, h4, h5 { color: #0F172A !important; font-family: 'Inter', sans-serif; letter-spacing: -0.01em; }
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li { color: #1E293B; }
[data-testid="stWidgetLabel"] p, label { color: #334155 !important; font-weight: 600 !important; font-size: .85rem !important; }

section[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E2E8F0; }
section[data-testid="stSidebar"] div[role="radiogroup"] > label { padding: 7px 10px; border-radius: 10px; transition: background .15s; }
section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover { background: #EFF6FF; }
.side-brand { display:flex; align-items:center; gap:10px; margin-bottom:.3rem; }
.side-logo { background: linear-gradient(135deg, #0F2A5C, #2563EB); color:#fff; width:40px; height:40px; border-radius:11px;
             display:flex; align-items:center; justify-content:center; font-size:1.3rem; box-shadow:0 4px 12px rgba(37,99,235,.35); }
.side-title { font-weight:800; font-size:1.05rem; color:#0F172A; line-height:1.1; }
.side-sub { font-size:.75rem; color:#64748B; }
.side-label { font-size:.7rem; font-weight:700; letter-spacing:.1em; color:#94A3B8; margin:4px 0 2px 2px; }
.status { border-radius:12px; padding:10px 12px; margin:8px 0; border:1px solid; }
.status.ok  { background:#ECFDF5; border-color:#A7F3D0; }
.status.bad { background:#FEF2F2; border-color:#FECACA; }
.status b { font-size:.9rem; color:#0F172A; }
.status span { display:block; font-size:.76rem; color:#475569; margin-top:2px; }

[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="base-input"] {
    background:#FFFFFF !important; border-color:#CBD5E1 !important; color:#0F172A !important; }
span[data-baseweb="tag"] { background:#DBEAFE !important; color:#1E3A8A !important; border-radius:6px; }
span[data-baseweb="tag"] svg { fill:#1E3A8A !important; }
.stButton button, .stDownloadButton button, .stFormSubmitButton button {
    border-radius: 10px; font-weight: 700; padding: .45rem 1.1rem; }

.hero { border-radius: 18px; padding: 1.4rem 1.8rem; margin-bottom: 1.1rem; color:#fff;
        box-shadow: 0 10px 28px rgba(15,23,42,.16); display:flex; align-items:center; gap:18px; }
.hero-icon { font-size: 2.4rem; background: rgba(255,255,255,.2); width:66px; height:66px; border-radius:18px;
             display:flex; align-items:center; justify-content:center; flex-shrink:0; }
.hero h1 { color:#fff !important; font-size:1.65rem; font-weight:800; margin:0; }
.hero p { color:rgba(255,255,255,.92); margin:.2rem 0 0 0; font-size:.98rem; }
.hero .tag { display:inline-block; margin-top:.5rem; background:rgba(255,255,255,.2); border:1px solid rgba(255,255,255,.35);
             border-radius:999px; padding:2px 12px; font-size:.76rem; font-weight:600; }

.kpi { background:#fff; border:1px solid #E2E8F0; border-radius:14px; padding:15px 18px;
       box-shadow:0 1px 3px rgba(15,23,42,.06); margin-bottom:12px; border-top:3px solid var(--c); }
.kpi-top { display:flex; justify-content:space-between; align-items:center; }
.kpi-label { color:#64748B; font-size:.78rem; font-weight:700; text-transform:uppercase; letter-spacing:.05em; }
.kpi-icon { width:34px; height:34px; border-radius:9px; display:flex; align-items:center; justify-content:center; font-size:1.05rem; }
.kpi-value { color:#0F172A; font-size:1.8rem; font-weight:800; margin-top:6px; line-height:1.15; }
.kpi-sub { color:#64748B; font-size:.78rem; margin-top:3px; }

div[data-testid="stVerticalBlockBorderWrapper"] { background:#fff; border-radius:14px; border-color:#E2E8F0;
       box-shadow:0 1px 3px rgba(15,23,42,.06); }
.card-title { font-weight:700; font-size:1.02rem; color:#0F172A; margin-bottom:2px; }
.card-sub { color:#64748B; font-size:.82rem; margin-bottom:8px; }
.section { font-weight:800; font-size:1.1rem; color:#0F172A; margin:8px 0; }
.note { background:#EFF6FF; border-left:4px solid #2563EB; border-radius:8px; padding:9px 13px; font-size:.86rem; color:#1E293B; margin-top:6px; }

.rec-card { background:#fff; border:1px solid #E2E8F0; border-radius:14px; padding:14px 18px; margin:6px 0 12px 0;
            box-shadow:0 1px 3px rgba(15,23,42,.06); }
.rc-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:10px; }
.rc-title { font-weight:800; font-size:1rem; color:#0F172A; }
.badge { border-radius:999px; padding:3px 12px; font-size:.78rem; font-weight:700; }
.rc-grid { display:grid; grid-template-columns:repeat(4, 1fr); gap:10px; }
.rc-item { background:#F8FAFC; border-radius:10px; padding:8px 12px; }
.rc-item span { display:block; font-size:.7rem; color:#64748B; font-weight:600; text-transform:uppercase; letter-spacing:.04em; }
.rc-item b { font-size:.95rem; color:#0F172A; }
.rules li { margin-bottom:4px; font-size:.86rem; }
.foot { text-align:center; color:#94A3B8; font-size:.78rem; margin-top:1.5rem; }
@media (max-width: 900px) { .rc-grid { grid-template-columns:repeat(2, 1fr); } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ==================================================================
# UI helpers
# ==================================================================
def hero(name, backend_label):
    icon, c1, c2, accent, sub = PAGES[name]
    st.markdown(
        f'<div class="hero" style="background:linear-gradient(120deg,{c1},{c2})">'
        f'<div class="hero-icon">{icon}</div><div><h1>{name}</h1><p>{sub}</p>'
        f'<span class="tag">Connected to {backend_label}</span></div></div>',
        unsafe_allow_html=True,
    )
    # colour the primary buttons to match the page (green = create, amber = update, red = delete ...)
    st.markdown(
        f"<style>button[kind='primary'], button[data-testid='stBaseButton-primary'], "
        f"button[data-testid='stBaseButton-primaryFormSubmit'] {{ background:{accent} !important; "
        f"border-color:{accent} !important; color:#fff !important; }}</style>",
        unsafe_allow_html=True,
    )


def kpi(label, value, sub, icon, color):
    st.markdown(
        f'<div class="kpi" style="--c:{color}"><div class="kpi-top"><div class="kpi-label">{label}</div>'
        f'<div class="kpi-icon" style="background:{color}22;color:{color}">{icon}</div></div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def card_title(title, sub=""):
    st.markdown(f'<div class="card-title">{title}</div><div class="card-sub">{sub}</div>', unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="note">💡 {text}</div>', unsafe_allow_html=True)


def record_card(rec, title, accent):
    risk = rec["peak_demand_risk"]
    color = RISK_COLORS.get(risk, "#64748B")
    items = [
        ("Date & time", rec["date_time"]), ("City zone", rec["city_zone"]),
        ("Station type", rec["station_type"]), ("Vehicles", f"{int(rec['vehicles_charged'])}"),
        ("Duration", f"{float(rec['avg_charging_duration_minutes']):.1f} min"),
        ("Energy", f"{float(rec['energy_dispensed_kwh']):.1f} kWh"),
        ("Grid load", f"{float(rec['grid_load_mw']):.1f} MW"),
        ("Renewable", f"{float(rec['renewable_energy_pct']):.1f}%"),
    ]
    cells = "".join(f'<div class="rc-item"><span>{k}</span><b>{v}</b></div>' for k, v in items)
    st.markdown(
        f'<div class="rec-card" style="border-top:4px solid {accent}"><div class="rc-head">'
        f'<div class="rc-title">{title}</div><span class="badge" style="background:{color}22;color:{color}">'
        f'● {risk} risk</span></div><div class="rc-grid">{cells}</div></div>',
        unsafe_allow_html=True,
    )


def style_fig(fig, height=320):
    fig.update_layout(
        template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#334155", size=12), height=height,
        margin=dict(l=10, r=10, t=20, b=10), legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
    )
    fig.update_xaxes(gridcolor="#EEF2F7", zeroline=False)
    fig.update_yaxes(gridcolor="#EEF2F7", zeroline=False)
    return fig


def show_chart(fig):
    st.plotly_chart(fig, theme=None)


def show_table(frame, **kwargs):
    try:
        st.dataframe(frame, hide_index=True, width="stretch", **kwargs)
    except Exception:  # older Streamlit versions
        st.dataframe(frame, hide_index=True, use_container_width=True, **kwargs)


def set_flash(kind, message, table=None):
    st.session_state["flash"] = (kind, message, table)


def show_flash():
    flash = st.session_state.pop("flash", None)
    if not flash:
        return False
    kind, message, table = flash
    {"success": st.success, "error": st.error, "info": st.info, "warning": st.warning}[kind](message)
    if table is not None:
        show_table(table)
    return True


def display_frame(df):
    """Friendlier column values for tables (risk with colour dots)."""
    out = df.copy()
    if "peak_demand_risk" in out.columns:
        out["peak_demand_risk"] = out["peak_demand_risk"].map(RISK_ICON).fillna(out["peak_demand_risk"])
    return out


TABLE_CONFIG = {
    "record_id": st.column_config.NumberColumn("ID", format="%d", width="small"),
    "date_time": st.column_config.TextColumn("Date & time"),
    "city_zone": st.column_config.TextColumn("Zone"),
    "station_type": st.column_config.TextColumn("Station"),
    "vehicles_charged": st.column_config.NumberColumn("Vehicles", format="%d"),
    "avg_charging_duration_minutes": st.column_config.NumberColumn("Duration (min)", format="%.1f"),
    "energy_dispensed_kwh": st.column_config.NumberColumn("Energy (kWh)", format="%.1f"),
    "grid_load_mw": st.column_config.NumberColumn("Grid load (MW)", format="%.1f"),
    "renewable_energy_pct": st.column_config.ProgressColumn("Renewable %", min_value=0, max_value=100, format="%.1f"),
    "peak_demand_risk": st.column_config.TextColumn("Risk"),
}


def id_finder(cfg, key):
    """Small search helper so users can discover a record ID."""
    with st.expander("🔎 Don't know the ID? Search for it"):
        text = st.text_input("Search by zone, station, risk or date", key=f"{key}_find",
                             placeholder="e.g. West Supercharger  /  2024-03-05  /  High")
        if text.strip():
            words = text.strip().split()
            found = db.fetch_records(cfg, {"text": words[0]}, limit=200)
            for extra in words[1:]:
                found = found[found.apply(lambda r: extra.lower() in " ".join(map(str, r.values)).lower(), axis=1)]
            if found.empty:
                st.info("No matching records.")
            else:
                show_table(display_frame(found.head(8)), column_config=TABLE_CONFIG)


def to_datetime(text):
    return datetime.strptime(str(text)[:19], db.DT_FORMAT)


# ==================================================================
# Sidebar: navigation + database selector
# ==================================================================
if "qlog" not in st.session_state:
    st.session_state["qlog"] = []


def mysql_defaults():
    defaults = {"host": "localhost", "port": "3306", "user": "root", "password": "", "database": "ev_charging"}
    try:  # optional: values from .streamlit/secrets.toml
        section = st.secrets["mysql"]
        for key in defaults:
            if key in section:
                defaults[key] = str(section[key])
    except Exception:
        pass
    return defaults


def probe(cfg):
    """Return (record_count, error). SQLite tables are created automatically if missing."""
    try:
        return db.count_records(cfg), None
    except db.DBError as err:
        if err.kind == "query" and cfg["backend"] == "sqlite":
            try:
                db.init_schema(cfg)
                return db.count_records(cfg), None
            except db.DBError as err2:
                return None, err2
        return None, err


with st.sidebar:
    st.markdown('<div class="side-brand"><div class="side-logo">⚡</div><div><div class="side-title">EV Records Manager</div>'
                '<div class="side-sub">CRUD with Streamlit &amp; DB-API</div></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="side-label">NAVIGATE</div>', unsafe_allow_html=True)
    page = st.radio("Navigate", list(PAGES), format_func=lambda p: f"{PAGES[p][0]}  {p}",
                    label_visibility="collapsed", key="nav")

    st.markdown("---")
    st.markdown('<div class="side-label">DATABASE</div>', unsafe_allow_html=True)
    backend_choice = st.radio("Database", ["SQLite", "MySQL"], horizontal=True,
                              label_visibility="collapsed", key="backend")

    defaults = mysql_defaults()
    for field, value in defaults.items():
        st.session_state.setdefault(f"my_{field}", value)
    if backend_choice == "MySQL":
        with st.expander("MySQL connection", expanded=not st.session_state.get("mysql_ok", False)):
            st.text_input("Host", key="my_host")
            c1, c2 = st.columns(2)
            c1.text_input("Port", key="my_port")
            c2.text_input("User", key="my_user")
            st.text_input("Password", type="password", key="my_password")
            st.text_input("Database name", key="my_database")

    cfg = db.make_cfg(
        backend=backend_choice.lower(),
        sqlite_path=SQLITE_PATH,
        mysql={f: st.session_state.get(f"my_{f}", defaults[f]) for f in defaults},
        log=st.session_state["qlog"],
    )
    total, conn_error = probe(cfg)
    st.session_state["mysql_ok"] = bool(backend_choice == "MySQL" and conn_error is None)

    if conn_error is None:
        place = SQLITE_PATH.name if cfg["backend"] == "sqlite" else f"{cfg['mysql']['host']}/{cfg['mysql']['database']}"
        st.markdown(f'<div class="status ok"><b>🟢 Connected · {backend_choice}</b>'
                    f'<span>{place} · {total:,} records</span></div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="status bad"><b>🔴 Not ready · {backend_choice}</b>'
                    f'<span>See the main panel for details</span></div>', unsafe_allow_html=True)
    st.caption("Python DB-API 2.0 · sqlite3 / mysql-connector")

backend_label = f"{backend_choice} · {total:,} records" if conn_error is None else backend_choice

# ==================================================================
# Connection / setup problems
# ==================================================================
if conn_error is not None:
    hero(page, backend_label)
    with st.container(border=True):
        if conn_error.kind == "connect":
            st.markdown("### 🔌 Can't reach the database")
            st.error(str(conn_error))
            st.markdown(
                "**Checklist**\n"
                "1. Is the MySQL server running?\n"
                "2. Are the host, port, user and password in the sidebar correct?\n"
                "3. Is `mysql-connector-python` installed? (`pip install -r requirements.txt`)\n"
                "4. Does the database exist? Use the button below to create it."
            )
        else:
            st.markdown("### 🧱 The table isn't set up yet")
            st.warning(str(conn_error))
        if cfg["backend"] == "mysql":
            if st.button("🛠️ Create database and tables", type="primary"):
                try:
                    db.create_mysql_database(cfg)
                    db.init_schema(cfg)
                    st.rerun()
                except db.DBError as err:
                    st.error(str(err))
    st.stop()

# first-run helper for an empty database
if total == 0:
    with st.container(border=True):
        st.markdown("### 🚀 This database is empty")
        st.write("Load the 2,800 sample EV charging records, or start fresh by creating your own.")
        if st.button("📥 Load sample data", type="primary"):
            try:
                loaded = db.seed_from_csv(cfg, CSV_PATH)
                set_flash("success", f"Loaded {loaded:,} records into {backend_choice}.")
                st.rerun()
            except db.DBError as err:
                st.error(str(err))


# ==================================================================
# PAGE: Dashboard
# ==================================================================
def page_dashboard():
    hero("Dashboard", backend_label)
    show_flash()
    if total == 0:
        return
    s = db.summary_stats(cfg)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi("Total records", f"{int(s['total']):,}", f"in {backend_choice}", "🗂", "#2563EB")
    with c2:
        kpi("Vehicles charged", f"{int(s['vehicles']):,}", f"{s['energy'] / 1000:,.1f} MWh delivered", "🚗", "#06B6D4")
    with c3:
        kpi("Avg grid load", f"{s['avg_load']:.0f} MW", f"range {s['min_load']:.0f}–{s['max_load']:.0f} MW", "⚡", "#F59E0B")
    with c4:
        kpi("High-risk share", f"{s['high'] / s['total'] * 100:.0f}%", f"{int(s['high']):,} records", "⚠️", "#EF4444")

    left, right = st.columns([1.7, 1])
    with left:
        with st.container(border=True):
            card_title("Average grid load per day", "Computed in SQL with GROUP BY DATE(date_time)")
            trend = db.daily_trend(cfg)
            trend["avg_load_7d"] = trend["avg_load"].rolling(7, min_periods=1).mean()
            fig = px.area(trend, x="day", y="avg_load_7d", labels={"day": "Date", "avg_load_7d": "Avg load, 7-day mean (MW)"},
                          color_discrete_sequence=[PRIMARY])
            show_chart(style_fig(fig, 300))
    with right:
        with st.container(border=True):
            card_title("Peak demand risk", "Share of records by risk level")
            risk = db.group_counts(cfg, "peak_demand_risk")
            fig = px.pie(risk, names="peak_demand_risk", values="records", hole=0.55, color="peak_demand_risk",
                         color_discrete_map=RISK_COLORS, category_orders={"peak_demand_risk": db.RISKS})
            fig.update_traces(textinfo="percent+label")
            fig.update_layout(showlegend=False)
            show_chart(style_fig(fig, 300))

    left, right = st.columns([1, 1.3])
    with left:
        with st.container(border=True):
            card_title("Records and renewable share by zone", "GROUP BY city_zone")
            zones = db.zone_averages(cfg).merge(db.group_counts(cfg, "city_zone"), on="city_zone")
            fig = px.bar(zones, x="city_zone", y="records", color="city_zone", text="records",
                         labels={"city_zone": "City zone", "records": "Records"}, color_discrete_sequence=PALETTE)
            fig.update_layout(showlegend=False)
            fig.update_traces(textposition="outside", cliponaxis=False)
            show_chart(style_fig(fig, 300))
    with right:
        with st.container(border=True):
            card_title("Latest records", "Newest five rows by ID")
            show_table(display_frame(db.fetch_records(cfg, order_by="record_id", ascending=False, limit=5)),
                       column_config=TABLE_CONFIG)
            note("Use <b>Create</b>, <b>Update</b> and <b>Delete</b> in the sidebar, then come back to see these numbers change.")


# ==================================================================
# PAGE: Create
# ==================================================================
def page_create():
    hero("Create", backend_label)
    show_flash()
    left, right = st.columns([1.7, 1])
    with left:
        with st.container(border=True):
            card_title("New charging record", "Every field is required. The record ID is generated by the database.")
            with st.form("create_form"):
                a, b = st.columns(2)
                d = a.date_input("Date", value=date.today())
                t = b.time_input("Time", value=dtime(12, 0))
                zone = a.selectbox("City zone", db.ZONES)
                station = b.selectbox("Station type", db.STATIONS)
                vehicles = a.number_input("Vehicles charged", 0, 500, 10, 1)
                duration = b.number_input("Avg charging duration (min)", 0.0, 1440.0, 60.0, 0.5)
                energy = a.number_input("Energy dispensed (kWh)", 0.0, 10000.0, 150.0, 0.5)
                load = b.number_input("Grid load (MW)", 0.0, 5000.0, 250.0, 0.5)
                renew = st.slider("Renewable energy share (%)", 0.0, 100.0, 45.0, 0.5)
                risk = st.radio("Peak demand risk", db.RISKS, index=1, horizontal=True)
                submitted = st.form_submit_button("➕ Add record", type="primary")

            if submitted:
                rec = {
                    "date_time": datetime.combine(d, t).replace(second=0, microsecond=0),
                    "city_zone": zone, "station_type": station, "vehicles_charged": vehicles,
                    "avg_charging_duration_minutes": duration, "energy_dispensed_kwh": energy,
                    "grid_load_mw": load, "renewable_energy_pct": renew, "peak_demand_risk": risk,
                }
                problems = db.validate_record(rec)
                try:
                    if not problems and db.duplicate_exists(cfg, rec):
                        problems.append("A record for this date, time, zone and station type already exists.")
                    if problems:
                        st.error("Please fix the following:\n\n" + "\n".join(f"- {p}" for p in problems))
                    else:
                        new_id = db.insert_record(cfg, rec)
                        st.session_state["last_created"] = (new_id, db.get_record(cfg, new_id))
                        st.success(f"✅ Record #{new_id} was added to {backend_choice}.")
                        st.toast(f"Record #{new_id} created", icon="✅")
                        st.balloons()
                except db.DBError as err:
                    st.error(f"❌ The database rejected this record: {err}")
    with right:
        with st.container(border=True):
            card_title("Validation rules", "Checked in Python before anything touches the database")
            st.markdown(
                '<ul class="rules"><li>Zone, station and risk must come from the allowed lists</li>'
                "<li>Vehicles: a whole number from 0 to 500</li>"
                "<li>Duration: 0.1 to 1,440 minutes</li>"
                "<li>Energy: 0 to 10,000 kWh &nbsp;·&nbsp; Grid load: 0 to 5,000 MW</li>"
                "<li>Renewable share: 0 to 100 %</li>"
                "<li>No duplicate (date, time, zone, station)</li></ul>"
                "<div class='note'>The database repeats the key rules as <b>CHECK constraints</b>, a second safety net.</div>",
                unsafe_allow_html=True,
            )
        created = st.session_state.get("last_created")
        if created and created[1]:
            record_card(created[1], f"✨ Last created · #{created[0]}", "#10B981")


# ==================================================================
# PAGE: Read
# ==================================================================
def reset_read_filters():
    """Changing the nonce gives every filter widget a brand-new key, which resets them all."""
    st.session_state["rd_nonce"] = st.session_state.get("rd_nonce", 0) + 1


def page_read():
    hero("Read", backend_label)
    show_flash()
    stats = db.summary_stats(cfg)
    lo, hi = float(stats["min_load"]), float(stats["max_load"])
    if hi <= lo:
        hi = lo + 1.0

    n = st.session_state.setdefault("rd_nonce", 0)
    with st.container(border=True):
        card_title("Search & filters", "Leave a filter empty to ignore it. Everything is applied with parameterized SQL.")
        text = st.text_input("🔍 Search", key=f"rd_text_{n}", placeholder="Try: North, Supercharger, High, 2024-02-14, or a record ID like 120")
        f1, f2, f3 = st.columns(3)
        zones = f1.multiselect("City zone", db.ZONES, key=f"rd_zones_{n}")
        stations = f2.multiselect("Station type", db.STATIONS, key=f"rd_stations_{n}")
        risks = f3.multiselect("Peak demand risk", db.RISKS, key=f"rd_risks_{n}")
        g1, g2 = st.columns([1, 1])
        use_date = g1.checkbox("Limit to a date range", key=f"rd_usedate_{n}")
        date_from = date_to = None
        if use_date:
            span = g1.date_input("Date range", value=(date(2024, 1, 1), date(2024, 4, 26)), key=f"rd_dates_{n}")
            if isinstance(span, (tuple, list)) and len(span) == 2:
                date_from, date_to = span
        load_range = g2.slider("Grid load (MW)", lo, hi, (lo, hi), key=f"rd_load_{n}_{lo}_{hi}")
        h1, h2, h3, h4 = st.columns([1.3, 1, 1, 0.8])
        sort_label = h1.selectbox("Sort by", [db.LABELS[c] for c in db.ALL_COLUMNS], key=f"rd_sort_{n}")
        order = h2.radio("Order", ["Ascending", "Descending"], horizontal=True, key=f"rd_order_{n}")
        page_size = h3.selectbox("Rows per page", [10, 25, 50, 100], index=1, key=f"rd_size_{n}")
        h4.markdown("<div style='height:1.7rem'></div>", unsafe_allow_html=True)
        h4.button("↺ Reset", on_click=reset_read_filters)

    narrowed = (load_range[0] > lo) or (load_range[1] < hi)
    filters = {
        "text": text, "zones": zones, "stations": stations, "risks": risks,
        "date_from": date_from, "date_to": date_to,
        "load_min": load_range[0] if narrowed else None,
        "load_max": load_range[1] if narrowed else None,
    }
    sort_col = {db.LABELS[c]: c for c in db.ALL_COLUMNS}[sort_label]

    matches = db.count_records(cfg, filters)
    pages = max(1, math.ceil(matches / page_size))
    st.markdown("")
    top1, top2 = st.columns([3, 1])
    page_no = top2.number_input("Page", 1, pages, 1, key=None) if pages > 1 else 1
    start = (int(page_no) - 1) * page_size
    top1.markdown(
        f"<div class='section'>{matches:,} matching record{'s' if matches != 1 else ''}"
        f"<span style='font-weight:500;color:#64748B;font-size:.9rem'> &nbsp;of {total:,} total</span></div>",
        unsafe_allow_html=True,
    )

    if matches == 0:
        st.info("🔍 No records found. Try a different search term or click **Reset** to clear the filters.")
        return

    frame = db.fetch_records(cfg, filters, sort_col, order == "Ascending", page_size, start)
    show_table(display_frame(frame), column_config=TABLE_CONFIG)
    d1, d2 = st.columns([3, 1])
    d1.caption(f"Showing rows {start + 1:,}–{start + len(frame):,} · page {int(page_no)} of {pages}")
    d2.download_button("⬇ Download this page (CSV)", frame.to_csv(index=False), "ev_records_page.csv", "text/csv")

    with st.expander("📈 Quick stats for this search"):
        c1, c2 = st.columns(2)
        with c1:
            zone_df = db.group_counts(cfg, "city_zone", filters)
            fig = px.bar(zone_df, x="city_zone", y="records", color="city_zone", color_discrete_sequence=PALETTE,
                         labels={"city_zone": "City zone", "records": "Matching records"}, text="records")
            fig.update_layout(showlegend=False)
            show_chart(style_fig(fig, 260))
        with c2:
            risk_df = db.group_counts(cfg, "peak_demand_risk", filters)
            fig = px.bar(risk_df, x="peak_demand_risk", y="records", color="peak_demand_risk",
                         color_discrete_map=RISK_COLORS, labels={"peak_demand_risk": "Risk", "records": "Matching records"},
                         text="records", category_orders={"peak_demand_risk": db.RISKS})
            fig.update_layout(showlegend=False)
            show_chart(style_fig(fig, 260))


# ==================================================================
# PAGE: Update
# ==================================================================
def page_update():
    hero("Update", backend_label)
    flashed = show_flash()
    if total == 0:
        st.info("There are no records to update yet.")
        return
    low, high = db.id_bounds(cfg)
    with st.container(border=True):
        card_title("Step 1 · Choose a record", f"IDs currently range from {low} to {high}")
        rid = int(st.number_input("Record ID", min_value=1, value=int(low), step=1, key="upd_id"))
        id_finder(cfg, "upd")

    rec = db.get_record(cfg, rid)
    if rec is None:
        if not flashed:
            st.error(f"❌ No record found with ID {rid}.")
        return
    record_card(rec, f"Current values · record #{rid}", "#F59E0B")

    with st.container(border=True):
        card_title("Step 2 · Edit the values", "Only the fields you change will be reported as changes")
        k = f"{rid}"
        with st.form(f"update_form_{k}"):
            current = to_datetime(rec["date_time"])
            a, b = st.columns(2)
            d = a.date_input("Date", value=current.date(), key=f"u_date_{k}")
            t = b.time_input("Time", value=current.time(), key=f"u_time_{k}")
            zone = a.selectbox("City zone", db.ZONES, index=db.ZONES.index(rec["city_zone"]), key=f"u_zone_{k}")
            station = b.selectbox("Station type", db.STATIONS, index=db.STATIONS.index(rec["station_type"]), key=f"u_station_{k}")
            vehicles = a.number_input("Vehicles charged", 0, 500, int(rec["vehicles_charged"]), 1, key=f"u_veh_{k}")
            duration = b.number_input("Avg charging duration (min)", 0.0, 1440.0, float(rec["avg_charging_duration_minutes"]), 0.5, key=f"u_dur_{k}")
            energy = a.number_input("Energy dispensed (kWh)", 0.0, 10000.0, float(rec["energy_dispensed_kwh"]), 0.5, key=f"u_en_{k}")
            load = b.number_input("Grid load (MW)", 0.0, 5000.0, float(rec["grid_load_mw"]), 0.5, key=f"u_load_{k}")
            renew = st.slider("Renewable energy share (%)", 0.0, 100.0, float(rec["renewable_energy_pct"]), 0.5, key=f"u_ren_{k}")
            risk = st.radio("Peak demand risk", db.RISKS, index=db.RISKS.index(rec["peak_demand_risk"]), horizontal=True, key=f"u_risk_{k}")
            submitted = st.form_submit_button("💾 Save changes", type="primary")

        if submitted:
            new = {
                "date_time": datetime.combine(d, t).replace(second=0, microsecond=0), "city_zone": zone,
                "station_type": station, "vehicles_charged": vehicles, "avg_charging_duration_minutes": duration,
                "energy_dispensed_kwh": energy, "grid_load_mw": load, "renewable_energy_pct": renew,
                "peak_demand_risk": risk,
            }
            problems = db.validate_record(new)
            try:
                if not problems and db.duplicate_exists(cfg, new, exclude_id=rid):
                    problems.append("Another record already uses this date, time, zone and station type.")
                if problems:
                    st.error("Please fix the following:\n\n" + "\n".join(f"- {p}" for p in problems))
                    return
                rows = []
                for col in db.COLUMNS:
                    old_v, new_v = rec[col], new[col]
                    if col == "date_time":
                        new_v = new_v.strftime(db.DT_FORMAT)
                        same = str(old_v)[:19] == new_v
                    elif col in db.NUMERIC:
                        same = abs(float(old_v) - float(new_v)) < 1e-9
                    else:
                        same = old_v == new_v
                    if not same:
                        rows.append({"Field": db.LABELS[col], "Before": str(old_v), "After": str(new_v)})
                if not rows:
                    st.info("ℹ️ Nothing was changed, so nothing was saved.")
                    return
                db.update_record(cfg, rid, new)
                set_flash("success", f"✅ Record #{rid} updated in {backend_choice} ({len(rows)} field(s) changed).",
                          pd.DataFrame(rows))
                st.toast(f"Record #{rid} updated", icon="✏️")
                st.rerun()
            except db.DBError as err:
                st.error(f"❌ Update failed and was rolled back: {err}")


# ==================================================================
# PAGE: Delete
# ==================================================================
def page_delete():
    hero("Delete", backend_label)
    flashed = show_flash()

    trash = st.session_state.get("last_deleted")
    if trash:
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"**↩ Changed your mind?** Record **#{trash['record_id']}** was deleted a moment ago.")
            if c2.button("Restore it"):
                try:
                    body = {k: v for k, v in trash.items() if k != "record_id"}
                    db.insert_record(cfg, body, record_id=trash["record_id"])
                    st.session_state.pop("last_deleted")
                    set_flash("success", f"✅ Record #{trash['record_id']} was restored.")
                    st.rerun()
                except db.DBError as err:
                    st.error(f"Could not restore: {err}")

    if total == 0:
        st.info("There are no records to delete.")
        return
    low, high = db.id_bounds(cfg)
    with st.container(border=True):
        card_title("Step 1 · Choose a record", f"IDs currently range from {low} to {high}")
        rid = int(st.number_input("Record ID", min_value=1, value=int(high), step=1, key="del_id"))
        id_finder(cfg, "del")

    rec = db.get_record(cfg, rid)
    if rec is None:
        if not flashed:
            st.error(f"❌ No record found with ID {rid}.")
        return
    record_card(rec, f"Record to delete · #{rid}", "#EF4444")

    with st.container(border=True):
        card_title("Step 2 · Confirm", "Deleting cannot be undone from the database, so we ask twice")
        sure = st.checkbox(f"I understand that record #{rid} will be permanently removed", key=f"del_chk_{rid}")
        typed = st.text_input(f"Type the record ID ({rid}) to confirm", key=f"del_txt_{rid}")
        ready = sure and typed.strip() == str(rid)
        if st.button("🗑️ Delete permanently", type="primary", disabled=not ready):
            try:
                removed = db.delete_record(cfg, rid)
                if removed:
                    st.session_state["last_deleted"] = rec
                    set_flash("success", f"✅ Record #{rid} was deleted from {backend_choice}. You can undo this above.")
                    st.toast(f"Record #{rid} deleted", icon="🗑️")
                else:
                    set_flash("error", f"❌ Nothing was deleted - record #{rid} no longer exists.")
                st.rerun()
            except db.DBError as err:
                st.error(f"❌ Delete failed and was rolled back: {err}")


# ==================================================================
# PAGE: SQL Inspector
# ==================================================================
def page_inspector():
    hero("SQL Inspector", backend_label)
    show_flash()
    tab1, tab2, tab3 = st.tabs(["🧾 Query log", "🛡️ Security lab", "📐 Schema & DB-API"])

    with tab1:
        log = pd.DataFrame(st.session_state["qlog"][::-1])
        if log.empty:
            st.info("No queries yet. Use any page and they will appear here.")
        else:
            m1, m2, m3, m4 = st.columns(4)
            with m1:
                kpi("Queries run", f"{len(log)}", "this session", "🧾", "#8B5CF6")
            with m2:
                kpi("Writes", f"{int(log['operation'].isin(['INSERT', 'UPDATE', 'DELETE']).sum())}", "INSERT / UPDATE / DELETE", "✍️", "#10B981")
            with m3:
                kpi("Errors", f"{int((log['status'] == 'ERROR').sum())}", "rolled back safely", "⛔", "#EF4444")
            with m4:
                kpi("Avg time", f"{log['ms'].mean():.1f} ms", "per statement", "⏱", "#2563EB")
            ops = st.multiselect("Show operations", sorted(log["operation"].unique()), default=sorted(log["operation"].unique()))
            view = log[log["operation"].isin(ops)][["time", "database", "operation", "status", "ms", "rows", "sql", "params", "error"]]
            show_table(view, column_config={
                "sql": st.column_config.TextColumn("SQL (note the ? placeholders)", width="large"),
                "params": st.column_config.TextColumn("Parameters (sent separately)", width="medium"),
            })
            if st.button("Clear log"):
                st.session_state["qlog"].clear()
                st.rerun()

    with tab2:
        with st.container(border=True):
            card_title("Try a SQL injection attack", "Type a malicious value. The app passes it as a parameter, so it stays harmless text.")
            payload = st.text_input("Malicious input", value="Central' OR '1'='1")
            if st.button("Run the safe query", type="primary"):
                try:
                    out = db.execute(cfg, "SELECT record_id, city_zone FROM charging_records WHERE city_zone = ? LIMIT 5",
                                     (payload,), fetch="all")
                    st.success(f"✅ Safe query returned **{len(out['rows'])}** rows. The input was treated as a plain value, so no data leaked.")
                    st.code("SELECT record_id, city_zone FROM charging_records WHERE city_zone = ?     -- parameter: "
                            + repr(payload), language="sql")
                    st.markdown("**An unsafe app that glues text into the query would have built this instead (never executed here):**")
                    st.code(f"SELECT record_id, city_zone FROM charging_records WHERE city_zone = '{payload}'", language="sql")
                    note("With string concatenation, the quote in the input would end the text early and "
                         "<code>OR '1'='1'</code> would make the condition always true, returning every row.")
                except db.DBError as err:
                    st.error(str(err))

    with tab3:
        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                card_title("SQLite schema")
                st.code(db.DDL_SQLITE[0], language="sql")
        with c2:
            with st.container(border=True):
                card_title("MySQL schema")
                st.code(db.DDL_MYSQL[0], language="sql")
        with st.container(border=True):
            card_title("DB-API 2.0 flow used in db.py")
            st.code(
                "conn = connect(...)            # sqlite3.connect / mysql.connector.connect\n"
                "cur  = conn.cursor()\n"
                "cur.execute(sql, params)       # parameterized, never string-formatted\n"
                "rows = cur.fetchall()          # reads\n"
                "conn.commit()                  # writes succeed together ...\n"
                "conn.rollback()                # ... or none of them do\n"
                "cur.close(); conn.close()      # always, in a finally block",
                language="python",
            )


# ==================================================================
# Router
# ==================================================================
{
    "Dashboard": page_dashboard, "Create": page_create, "Read": page_read,
    "Update": page_update, "Delete": page_delete, "SQL Inspector": page_inspector,
}[page]()

st.markdown('<div class="foot">EV Records Manager · Streamlit + Python DB-API 2.0 · SQLite &amp; MySQL</div>', unsafe_allow_html=True)
