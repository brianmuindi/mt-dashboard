# mt_unvisted_report_dashboard_v3.py
# Executive-safe Streamlit dashboard:
# - Auth (streamlit-authenticator, version-safe, single login form)
# - Light-mode management UI + readable hover buttons
# - Friendly errors (no red traceback)
# - Save uploads once to ./data_uploads and reuse on refresh/restart
# - Filters apply everywhere (region/supervisor/key accounts/rep ranking/detail/download)
# - Supervisor mapping UI HIDDEN (auto-detected only)

import io
import inspect
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit_authenticator as stauth


# ----------------------------
# CONFIG
# ----------------------------
APP_TITLE = "📊 Unvisited Outlets — Executive Dashboard"

UNVISITED_DEFAULT = "unvisited_outlets_1770194316603.xlsx"
MERCH_DEFAULT = "Field Merchandisers.xlsx"

KEY_CUSTOMERS = ["CHANDARANA", "CARREFOUR", "NAIVAS", "QUICKMART", "MAGUNAS"]

DATA_DIR = Path("data_uploads")
DATA_DIR.mkdir(exist_ok=True)
SAVED_UNVISITED_NAME = "unvisited_outlets.xlsx"
SAVED_MERCH_NAME = "field_merchandisers.xlsx"

st.set_page_config(
    page_title="Unvisited Outlets Executive Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ----------------------------
# UI (LIGHT THEME + BUTTON HOVER READABILITY)
# ----------------------------
def inject_light_theme_css():
    st.markdown(
        """
        <style>
          .stApp { background: #f6f7fb; }
          .block-container { padding-top: 1.2rem; padding-bottom: 2rem; }

          section[data-testid="stSidebar"] {
            background: #ffffff;
            border-right: 1px solid #ececf2;
          }

          .dash-title { font-size: 1.55rem; font-weight: 800; color: #111827; margin: 0; }
          .dash-subtitle { margin-top: .25rem; color: #6b7280; font-size: .95rem; }

          .pill {
            display: inline-block;
            padding: 0.2rem 0.55rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            border: 1px solid #e5e7eb;
            background: #ffffff;
            color: #374151;
            margin-right: .35rem;
          }
          .pill-green { background: #ecfdf5; border-color: #a7f3d0; color: #065f46; }
          .pill-amber { background: #fffbeb; border-color: #fde68a; color: #92400e; }
          .pill-blue  { background: #eff6ff; border-color: #bfdbfe; color: #1d4ed8; }

          .card {
            background: #ffffff;
            border: 1px solid #ececf2;
            border-radius: 16px;
            padding: 14px 14px;
            box-shadow: 0 1px 2px rgba(0,0,0,.04);
          }
          .card h4 { margin: 0; font-size: 0.88rem; font-weight: 700; color: #6b7280; }
          .card .value { margin-top: 6px; font-size: 1.4rem; font-weight: 850; color: #111827; }
          .card .hint { margin-top: 4px; font-size: .82rem; color: #6b7280; }

          [data-testid="stDataFrame"] {
            border-radius: 14px;
            overflow: hidden;
            border: 1px solid #ececf2;
          }

          hr { border: none; border-top: 1px solid #ececf2; margin: 1rem 0; }

          button { transition: all 0.25s ease !important; }

          /* ✅ BUTTON HOVER READABILITY */
          button[kind="primary"]{
            background-color: #2563eb !important;
            color: #ffffff !important;
            border-radius: 10px !important;
            font-weight: 650 !important;
            border: 1px solid #2563eb !important;
          }
          button[kind="primary"]:hover{
            background-color: #1d4ed8 !important;
            color: #ffffff !important;
            border: 1px solid #1d4ed8 !important;
          }

          button[kind="secondary"]{
            color: #111827 !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
          }
          button[kind="secondary"]:hover{
            background-color: #e5e7eb !important;
            color: #111827 !important;
          }

          /* File uploader button */
          [data-testid="stFileUploader"] button{
            background-color: #2563eb !important;
            color: #ffffff !important;
            border-radius: 10px !important;
            border: 1px solid #2563eb !important;
            font-weight: 650 !important;
          }
          [data-testid="stFileUploader"] button:hover{
            background-color: #1d4ed8 !important;
            color: #ffffff !important;
            border: 1px solid #1d4ed8 !important;
          }

          footer { visibility: hidden; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, hint: str = ""):
    st.markdown(
        f"""
        <div class="card">
          <h4>{label}</h4>
          <div class="value">{value}</div>
          <div class="hint">{hint}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ----------------------------
# AUTH (Option B) - secrets.toml
# ----------------------------
def build_auth_config_from_secrets():
    if "auth" not in st.secrets:
        return None

    auth = st.secrets["auth"]
    cookie_name = auth.get("cookie_name", "unvisited_dashboard")
    cookie_key = auth.get("cookie_key", "CHANGE_ME")
    cookie_expiry_days = int(auth.get("cookie_expiry_days", 7))

    users = auth.get("users", None)
    if not users:
        try:
            users = auth["users"]
        except Exception:
            users = None

    if not users:
        return None

    credentials = {"usernames": {}}
    for username, meta in users.items():
        credentials["usernames"][username] = {
            "name": meta.get("name", username),
            "password": meta.get("password", ""),
        }

    return credentials, cookie_name, cookie_key, cookie_expiry_days


def require_login():
    cfg = build_auth_config_from_secrets()
    if cfg is None:
        st.error("❌ Authentication is not configured.")
        st.info("Create `.streamlit/secrets.toml` with users and bcrypt hashed passwords.")
        st.stop()

    credentials, cookie_name, cookie_key, cookie_expiry_days = cfg

    authenticator = stauth.Authenticate(
        credentials=credentials,
        cookie_name=cookie_name,
        key=cookie_key,
        cookie_expiry_days=cookie_expiry_days,
    )

    # ✅ Single login call (avoids duplicate form key='Login')
    sig = inspect.signature(authenticator.login)
    params = sig.parameters

    args = []
    kwargs = {}

    if "location" in params:
        kwargs["location"] = "main"
    else:
        args.append("main")

    if "key" in params:
        kwargs["key"] = "login_form_main"

    result = authenticator.login(*args, **kwargs)

    # Some versions return tuple; others write to st.session_state
    if isinstance(result, (tuple, list)) and len(result) == 3:
        name, auth_status, username = result
    else:
        auth_status = st.session_state.get("authentication_status")
        name = st.session_state.get("name")
        username = st.session_state.get("username")

    if auth_status is False:
        st.error("❌ Incorrect username or password.")
        st.stop()

    if auth_status is None:
        st.info("🔐 Please log in to access the Executive Dashboard.")
        st.stop()

    with st.sidebar:
        st.markdown("---")
        st.success(f"👤 Logged in as: {name}")
        try:
            authenticator.logout("Logout", "sidebar")
        except TypeError:
            authenticator.logout("Logout")

    return name, username


# ----------------------------
# FILE SAVE/LOAD (friendly errors)
# ----------------------------
def save_uploaded_file(uploaded_file, target_name: str) -> Path:
    out_path = DATA_DIR / target_name
    out_path.write_bytes(uploaded_file.getvalue())
    return out_path


def load_excel_safely(path: Path, friendly_name: str) -> pd.DataFrame:
    try:
        return pd.read_excel(path)
    except FileNotFoundError:
        st.error(f"📁 {friendly_name} file not found.")
        st.info("Please upload the file using the sidebar.")
        st.stop()
    except Exception:
        st.error(f"⚠️ Unable to read {friendly_name}.")
        st.info("Ensure it is a valid Excel (.xlsx) file.")
        st.stop()


# ----------------------------
# DATA HELPERS
# ----------------------------
def standardize_cols(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    return df


def norm_name(s: pd.Series) -> pd.Series:
    return (
        s.astype("string")
        .str.upper()
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )


def pick_supervisor_col(columns: list[str]) -> str | None:
    candidates = [
        "SUPERVISOR", "SUPERVISOR NAME", "TEAM LEADER", "TEAMLEADER",
        "LINE MANAGER", "MANAGER", "REPORTING TO", "REPORTS TO"
    ]
    upper_map = {c.upper(): c for c in columns}
    for cand in candidates:
        if cand in upper_map:
            return upper_map[cand]
    return None


def clean_supervisor(s: pd.Series) -> pd.Series:
    s = s.astype("string").str.upper().str.strip()
    s = s.str.replace(r"^\(\s*\d+\s*\)\s*", "", regex=True)
    s = s.str.replace(r"\bSMS\b", "", regex=True)
    s = s.str.replace(r"\bE-?MAILS?\b", "", regex=True)
    s = s.str.replace(r"[()\[\],.]", " ", regex=True)
    s = s.str.replace(r"\s+", " ", regex=True).str.strip()
    s = s.str.replace(r"\b\d+\b", "", regex=True)
    s = s.str.replace(r"\s+", " ", regex=True).str.strip()
    s = s.str.replace(r"^(\w+)\s+(\w+).*$", r"\1 \2", regex=True)
    s = s.replace({"": pd.NA, "NAN": pd.NA, "NONE": pd.NA})
    return s


def normalize_region(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.strip().str.upper()
    s = s.replace({
        "MTN": "MOUNTAIN",
        "MOUNTAINS": "MOUNTAIN",
        "MOUNTAIN REGION": "MOUNTAIN",
        "RIFTVALLEY": "RIFT VALLEY",
        "COASTAL": "COAST",
    })
    s = s.str.replace(r"\s+", " ", regex=True)
    return s


def detect_key_account(customer_norm: str) -> str:
    if customer_norm is None or pd.isna(customer_norm):
        return "OTHER"
    txt = str(customer_norm)
    for k in KEY_CUSTOMERS:
        if k in txt:
            return k
    return "OTHER"


# ----------------------------
# FILTERS (ONE FUNCTION USED EVERYWHERE)
# ----------------------------
def apply_filters(
    df: pd.DataFrame,
    date_range,
    region_sel, rep_sel, route_sel,
    supervisor_sel,
    key_sel, only_key,
    search: str
) -> pd.DataFrame:
    fdf = df.copy()

    # Date
    if isinstance(date_range, tuple) and len(date_range) == 2 and all(date_range):
        start_date = pd.to_datetime(date_range[0])
        end_date = pd.to_datetime(date_range[1])
        fdf = fdf[(fdf["DATE"] >= start_date) & (fdf["DATE"] <= end_date)]

    # Region / Rep / Route / Supervisor
    if region_sel:
        fdf = fdf[fdf["REGION"].isin(region_sel)]
    if rep_sel:
        fdf = fdf[fdf["REP NAME"].isin(rep_sel)]
    if route_sel:
        fdf = fdf[fdf["ROUTE"].isin(route_sel)]
    if supervisor_sel:
        fdf = fdf[fdf["SUPERVISOR_CLEAN"].isin(supervisor_sel)]

    # Key Accounts
    if key_sel:
        fdf = fdf[fdf["KEY_ACCOUNT"].isin(key_sel)]
    if only_key:
        fdf = fdf[fdf["KEY_ACCOUNT"].isin(KEY_CUSTOMERS)]

    # Search
    if search:
        fdf = fdf[fdf["CUSTOMER"].astype("string").str.contains(search, case=False, na=False)]

    return fdf


# ----------------------------
# START APP
# ----------------------------
inject_light_theme_css()
require_login()

st.markdown(
    f"""
    <div class="card">
      <p class="dash-title">{APP_TITLE}</p>
      <p class="dash-subtitle">
        Management view: unvisited outlets, rep accountability, regional exposure, supervisor accountability, and key accounts.
      </p>
      <span class="pill pill-blue">Light Mode</span>
      <span class="pill pill-green">Key Accounts</span>
      <span class="pill pill-amber">Filters Everywhere</span>
    </div>
    """,
    unsafe_allow_html=True,
)
st.write("")

# Remember saved paths
st.session_state.setdefault("saved_unvisited_path", None)
st.session_state.setdefault("saved_merch_path", None)

# Sidebar: uploads + save + status + clear
with st.sidebar:
    st.markdown("## Data Sources")

    up_unvisited = st.file_uploader("Upload Unvisited Outlets (xlsx)", type=["xlsx"])
    up_merch = st.file_uploader("Upload Field Merchandisers (xlsx)", type=["xlsx"])

    if up_unvisited is not None:
        saved = save_uploaded_file(up_unvisited, SAVED_UNVISITED_NAME)
        st.session_state["saved_unvisited_path"] = str(saved)
        st.success("✅ Unvisited Outlets saved")

    if up_merch is not None:
        saved = save_uploaded_file(up_merch, SAVED_MERCH_NAME)
        st.session_state["saved_merch_path"] = str(saved)
        st.success("✅ Merchandisers file saved")

    saved_u = DATA_DIR / SAVED_UNVISITED_NAME
    saved_m = DATA_DIR / SAVED_MERCH_NAME
    st.caption(f"Saved Unvisited: {'✅' if saved_u.exists() else '❌'}")
    st.caption(f"Saved Merch:    {'✅' if saved_m.exists() else '❌'}")

    if st.button("🧹 Clear saved uploads"):
        st.session_state["saved_unvisited_path"] = None
        st.session_state["saved_merch_path"] = None
        try:
            saved_u.unlink(missing_ok=True)
            saved_m.unlink(missing_ok=True)
        except Exception:
            pass
        st.success("Cleared. Please upload again.")
        st.rerun()

    st.markdown("---")

# Load: saved > default
unvisited_path = (
    Path(st.session_state["saved_unvisited_path"])
    if st.session_state["saved_unvisited_path"]
    else (DATA_DIR / SAVED_UNVISITED_NAME if (DATA_DIR / SAVED_UNVISITED_NAME).exists() else Path(UNVISITED_DEFAULT))
)

merch_path = (
    Path(st.session_state["saved_merch_path"])
    if st.session_state["saved_merch_path"]
    else (DATA_DIR / SAVED_MERCH_NAME if (DATA_DIR / SAVED_MERCH_NAME).exists() else Path(MERCH_DEFAULT))
)

unvisited = standardize_cols(load_excel_safely(unvisited_path, "Unvisited Outlets"))
merch = standardize_cols(load_excel_safely(merch_path, "Field Merchandisers"))

# Validate required columns (friendly)
uv_required = {"CUSTOMER", "REP NAME", "ROUTE", "DATE"}
mf_required = {"FULL NAME", "REGION"}

uv_missing = uv_required - set(unvisited.columns)
mf_missing = mf_required - set(merch.columns)

if uv_missing:
    st.error("⚠️ Unvisited file format issue")
    st.info(f"Missing column(s): {', '.join(sorted(uv_missing))}")
    st.stop()

if mf_missing:
    st.error("⚠️ Merchandisers file format issue")
    st.info(f"Missing column(s): {', '.join(sorted(mf_missing))}")
    st.stop()

# ----------------------------
# ✅ HIDDEN Mapping: auto-detect supervisor column (NO UI)
# ----------------------------
supervisor_col = pick_supervisor_col(list(merch.columns))

# Merge prep
unvisited["DATE"] = pd.to_datetime(unvisited["DATE"], errors="coerce")
unvisited["REP NAME_NORM"] = norm_name(unvisited["REP NAME"])
merch["FULL NAME_NORM"] = norm_name(merch["FULL NAME"])

keep_cols = ["FULL NAME_NORM", "FULL NAME", "REGION"]
if supervisor_col:
    keep_cols.append(supervisor_col)

merch_small = merch[keep_cols].drop_duplicates()

df = unvisited.merge(
    merch_small,
    left_on="REP NAME_NORM",
    right_on="FULL NAME_NORM",
    how="left"
)

# Standardize region so "MOUNTAIN" doesn't disappear
if "REGION" in df.columns:
    df["REGION"] = normalize_region(df["REGION"])

# Rename supervisor column (if detected)
if supervisor_col and supervisor_col in df.columns:
    df = df.rename(columns={supervisor_col: "SUPERVISOR"})

df["SUPERVISOR_CLEAN"] = clean_supervisor(df["SUPERVISOR"]) if "SUPERVISOR" in df.columns else pd.NA

# Key accounts tagging
df["CUSTOMER_NORM"] = norm_name(df["CUSTOMER"])
df["KEY_ACCOUNT"] = df["CUSTOMER_NORM"].apply(detect_key_account)

# ----------------------------
# SIDEBAR FILTERS
# ----------------------------
with st.sidebar:
    st.markdown("## Filters")

    min_date = df["DATE"].min()
    max_date = df["DATE"].max()

    date_range = st.date_input(
        "Date range",
        value=(min_date.date() if pd.notna(min_date) else None,
               max_date.date() if pd.notna(max_date) else None),
        min_value=min_date.date() if pd.notna(min_date) else None,
        max_value=max_date.date() if pd.notna(max_date) else None
    )

    regions = sorted([x for x in df["REGION"].dropna().unique()])
    reps = sorted([x for x in df["REP NAME"].dropna().unique()])
    routes = sorted([x for x in df["ROUTE"].dropna().unique()])
    supervisors = sorted([x for x in df["SUPERVISOR_CLEAN"].dropna().unique()])

    region_sel = st.multiselect("Region(s)", regions, default=[])
    rep_sel = st.multiselect("Rep(s)", reps, default=[])
    route_sel = st.multiselect("Route(s)", routes, default=[])

    # Supervisor filter only shows if supervisor data exists (mapping hidden)
    supervisor_sel = st.multiselect("Supervisor(s)", supervisors, default=[]) if supervisors else []

    st.markdown("### Key Accounts")
    key_sel = st.multiselect("Key Customer(s)", KEY_CUSTOMERS, default=[])
    only_key = st.checkbox("Show Only Key Customers", value=False)

    search = st.text_input("Search customer (contains)", value="").strip()
    top_n = st.slider("Top N (Rep ranking)", 5, 50, 15)

# ✅ One filtered dataset used everywhere
fdf = apply_filters(
    df=df,
    date_range=date_range,
    region_sel=region_sel,
    rep_sel=rep_sel,
    route_sel=route_sel,
    supervisor_sel=supervisor_sel,
    key_sel=key_sel,
    only_key=only_key,
    search=search
)

# ----------------------------
# ALL SUMMARIES BUILT FROM fdf
# ----------------------------
key_df = fdf[fdf["KEY_ACCOUNT"].isin(KEY_CUSTOMERS)]

region_counts = (
    fdf.groupby("REGION")["CUSTOMER"]
    .count()
    .sort_values(ascending=False)
    .reset_index(name="Unvisited Count")
)

rep_region = (
    fdf.groupby(["REGION", "REP NAME"])["CUSTOMER"]
    .count()
    .reset_index(name="Unvisited Count")
    .sort_values(["REGION", "Unvisited Count"], ascending=[True, False])
)

key_summary = (
    key_df.groupby("KEY_ACCOUNT")["CUSTOMER"]
    .count()
    .sort_values(ascending=False)
    .reset_index(name="Unvisited Count")
)

sup_summary = (
    fdf.groupby("SUPERVISOR_CLEAN")["CUSTOMER"]
    .count()
    .sort_values(ascending=False)
    .reset_index(name="Unvisited Count")
)

show_cols = [c for c in ["ID", "CUSTOMER", "CUSTOMER CODE", "REP NAME", "ROUTE", "DATE",
                         "REGION", "SUPERVISOR", "SUPERVISOR_CLEAN", "KEY_ACCOUNT"] if c in fdf.columns]
detail = fdf[show_cols].sort_values(["DATE", "REGION", "SUPERVISOR_CLEAN", "REP NAME", "ROUTE", "CUSTOMER"])

# Management trust indicator
st.caption(
    f"Filters applied → Rows: {len(fdf):,} | Regions: {fdf['REGION'].nunique():,} | "
    f"Supervisors: {fdf['SUPERVISOR_CLEAN'].nunique():,} | Key account rows: {len(key_df):,}"
)

# ----------------------------
# TABS
# ----------------------------
tab_overview, tab_supervisor, tab_key, tab_region, tab_detail, tab_download = st.tabs(
    ["📌 Overview", "👥 Supervisors", "⭐ Key Accounts", "🗺️ Region & Reps", "📋 Detail", "⬇️ Download"]
)

with tab_overview:
    st.markdown("### Executive Summary")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1: kpi_card("Total Unvisited", f"{len(fdf):,}", "Filtered view")
    with c2: kpi_card("Unique Reps", f"{fdf['REP NAME'].nunique():,}", "Exposure scope")
    with c3: kpi_card("Unique Routes", f"{fdf['ROUTE'].nunique():,}", "Coverage gaps")
    with c4: kpi_card("Regions", f"{fdf['REGION'].nunique():,}", "Operational footprint")
    with c5: kpi_card("Supervisors", f"{fdf['SUPERVISOR_CLEAN'].nunique():,}", "Accountability")
    with c6: kpi_card("Unvisited Key Accounts", f"{len(key_df):,}", "MT / strategic risk")

    st.markdown("---")
    st.markdown("#### Unvisited by Region (Filtered)")
    if not region_counts.empty:
        st.bar_chart(region_counts.set_index("REGION")["Unvisited Count"], height=320)
    else:
        st.info("No REGION data available for current filters.")

with tab_supervisor:
    st.markdown("### Supervisor Accountability (Filtered)")
    if sup_summary.empty:
        st.info("No supervisor data for current filters.")
    else:
        st.dataframe(sup_summary, use_container_width=True)
        st.bar_chart(sup_summary.set_index("SUPERVISOR_CLEAN")["Unvisited Count"], height=300)

with tab_key:
    st.markdown("### Key Accounts (Filtered Everywhere)")
    k1, k2, k3 = st.columns(3)
    with k1: kpi_card("Unvisited Key Outlets", f"{len(key_df):,}", "Within current filters")
    with k2: kpi_card("Key Customers Affected", f"{key_df['KEY_ACCOUNT'].nunique():,}", "Chains impacted")
    with k3: kpi_card("Reps Involved", f"{key_df['REP NAME'].nunique():,}", "Accountability")

    st.markdown("---")
    if not key_summary.empty:
        st.bar_chart(key_summary.set_index("KEY_ACCOUNT")["Unvisited Count"], height=280)
        st.dataframe(key_summary, use_container_width=True)
    else:
        st.info("No Key Account unvisited data for current filters.")

    st.markdown("#### Key Accounts Detail (Filtered)")
    show_kcols = [c for c in ["CUSTOMER", "REP NAME", "ROUTE", "DATE", "REGION", "SUPERVISOR_CLEAN", "KEY_ACCOUNT"] if c in key_df.columns]
    st.dataframe(
        key_df[show_kcols].sort_values(["DATE", "KEY_ACCOUNT", "REGION", "SUPERVISOR_CLEAN", "REP NAME"]),
        use_container_width=True
    )

with tab_region:
    st.markdown("### Rep Accountability by Region (Filtered)")
    if rep_region.empty:
        st.info("No data to rank reps per region.")
    else:
        st.dataframe(rep_region.groupby("REGION").head(top_n), use_container_width=True)

    st.markdown("---")
    st.markdown("#### Region Summary (Filtered)")
    st.dataframe(region_counts, use_container_width=True)

with tab_detail:
    st.markdown("### Detailed Unvisited Outlets (Filtered)")
    st.dataframe(detail, use_container_width=True)

with tab_download:
    st.markdown("### Download (Filtered)")
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        detail.to_excel(writer, index=False, sheet_name="Detail")
        region_counts.to_excel(writer, index=False, sheet_name="Region Summary")
        rep_region.to_excel(writer, index=False, sheet_name="Rep x Region")
        sup_summary.to_excel(writer, index=False, sheet_name="Supervisor Summary")
        key_summary.to_excel(writer, index=False, sheet_name="Key Accounts Summary")
        key_df.to_excel(writer, index=False, sheet_name="Key Accounts Detail")

    st.download_button(
        "⬇️ Download Excel (Filtered: Detail + Summaries)",
        data=output.getvalue(),
        file_name="unvisited_outlets_executive_dashboard_filtered_export.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
