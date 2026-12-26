"""CGD Gas Allocation under Scarcity – LP website & simulator (Streamlit + PuLP).

Run locally:   streamlit run app.py
"""
from __future__ import annotations

import io
import os

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import content as C
import data as D
import engine as E

st.set_page_config(page_title="GAS-OPTIC – Gas Allocation Control Tower", page_icon="⛽", layout="wide")

SECTOR_COLORS = {"PNG Households": "#F28E2B", "CNG Stations": "#4E79A7", "Commercial": "#B07AA1",
                 "Industries": "#59A14F"}
SIDE_COLORS = {"Supplier": "#E15759", "MGL procurement": "#F1CE63", "MGL network": "#4E79A7"}
PAGES = ["🏠 Home", "🧮 Model & formulation", "⚙️ Simulator", "🧪 Scenarios (5)", "🆚 Compare scenarios",
         "🔎 Scarcity diagnosis & response", "🏛 Priority & regulations", "🚀 Future expansion & outlook",
         "📖 Terminology", "📚 References"]
GREEN = "background-color: rgba(46,204,113,0.32)"
RED = "background-color: rgba(231,76,60,0.28)"
SL_OPTS = ["Tier-wise (policy default)", "70%", "75%", "80%", "85%", "90%", "92.5%", "95%", "97.5%", "100%"]
HERE = os.path.dirname(os.path.abspath(__file__))


# ======================================================================================
# Cached wrappers
# ======================================================================================
@st.cache_data(show_spinner=False)
def load_builtin(name):
    return D.BUILTIN[name]()


@st.cache_data(show_spinner=False)
def load_upload(content: bytes):
    return D.from_excel(io.BytesIO(content))


@st.cache_data(show_spinner=False)
def c_solve(data, params):
    return E.solve(data, params)


@st.cache_data(show_spinner=False)
def c_diag(data, params):
    return E.diagnose(data, params)


@st.cache_data(show_spinner=False)
def c_response(data, params):
    return E.response_plan(data, params)


@st.cache_data(show_spinner=False)
def c_shadow_impact(data, params, pct):
    return E.shadow_impact(data, params, E.solve(data, params), pct)


@st.cache_data(show_spinner=False)
def c_demand_impact(data, params, pct):
    return E.demand_impact(data, params, E.solve(data, params), pct)


@st.cache_data(show_spinner=False)
def c_service(data, params):
    return E.service_sweep(data, params)


@st.cache_data(show_spinner=False)
def c_compare(data, params):
    return E.compare_scenarios(data, params)


@st.cache_data(show_spinner=False)
def c_compare_diag(data, params):
    rows = []
    for key, sc in E.SCENARIOS.items():
        dg = E.diagnose(E.apply_scenario(data, key), params)
        t = dg["totals"]
        rows.append({"Key": key, "Scenario": sc["title"], "Diagnosed": dg["verdict"],
                     "Physical shortage": dg["total"], "Supplier": t["Supplier"],
                     "MGL procurement": t["MGL procurement"], "MGL network": t["MGL network"],
                     "Supplier share": dg["supplier_share"]})
    return pd.DataFrame(rows)


@st.cache_data(show_spinner=False)
def c_case(data, params, key, optimise):
    return E.case_summary(data, params, key, optimise)


@st.cache_data(show_spinner=False)
def c_outlook(data, g1, g2, apm):
    return E.outlook(data, g1, g2, apm)


@st.cache_data(show_spinner=False)
def c_tornado(data, params, pct):
    return E.tornado(data, params, pct)


@st.cache_data(show_spinner=False)
def c_sweep(data, params, name, lo, hi):
    return E.sweep(data, params, name, lo, hi, 11)


@st.cache_data(show_spinner=False)
def c_heat(data, params):
    return E.heatmap(data, params)


# ======================================================================================
# Formatting helpers
# ======================================================================================
def money(v, scm_per_unit):
    """v is in (₹/SCM × volume unit). Show ₹ crore / lakh / ₹."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    r = v * scm_per_unit
    a = abs(r)
    if a >= 1e7:
        return f"₹{r / 1e7:,.1f} Cr"
    if a >= 1e5:
        return f"₹{r / 1e5:,.2f} L"
    return f"₹{r:,.0f}"


def money_unit(scm_per_unit):
    return ("₹ Cr", 1e7) if scm_per_unit >= 1e5 else ("₹", 1.0)


def to_money(series, scm_per_unit):
    lab, div = money_unit(scm_per_unit)
    return series * scm_per_unit / div


def pct(x):
    return "–" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.1%}"


def show(df, **kw):
    st.dataframe(df, width="stretch", hide_index=True, **kw)


def chart(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=40, b=10), legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch")


def rec(msg):
    """One-line recommendation box (green)."""
    st.markdown("<div style='border-left:6px solid #2ECC71;background:rgba(46,204,113,0.12);padding:8px 12px;"
                f"border-radius:6px;margin:6px 0 14px 0'>💡 <b>Recommendation:</b> {msg}</div>", unsafe_allow_html=True)


def paint(styler, good=(), bad=()):
    """Highlight whole rows: index labels in `good` green (recommended), in `bad` red."""
    good, bad = set(good), set(bad)
    return styler.apply(lambda r: [GREEN if r.name in good else (RED if r.name in bad else "")] * len(r), axis=1)


def credits_html(compact=False):
    c = C.CREDITS
    if compact:
        return (f"<div style='font-size:0.8em;opacity:0.8'>FDP: {c['FDP Course']}<br>{c['Organiser']}<br>"
                f"{' · '.join(a.split(',')[0] for a in c['Authors'])}<br>Mentor: {c['Supervisor cum Mentor']}</div>")
    authors = "".join(f"<li>{a}</li>" for a in c["Authors"])
    return ("<div style='border:1px solid rgba(127,127,127,0.35);border-radius:10px;padding:12px 18px;margin:4px 0 18px 0;"
            "background:rgba(127,127,127,0.07)'>"
            f"<b>FDP Course:</b> {c['FDP Course']}<br><b>Organiser:</b> {c['Organiser']}<br>"
            f"<b>Authors:</b><ul style='margin:2px 0 4px 0'>{authors}</ul>"
            f"<b>Supervisor cum Mentor:</b> {c['Supervisor cum Mentor']}</div>")


# ======================================================================================
# Sidebar – navigation, data, scenario and levers (same structure as the earlier dashboard)
# ======================================================================================
st.sidebar.markdown("## ⛽ GAS-OPTIC")
st.sidebar.caption("Gas Allocation and Supply Optimization through Intelligent Control Tower")
page = st.sidebar.radio("Go to", PAGES, label_visibility="collapsed")

st.sidebar.markdown("### 1 · Data")
src_choice = st.sidebar.radio("Source", list(D.BUILTIN.keys()) + ["Upload Excel"], index=0)
base_data, ds_name = None, src_choice
if src_choice == "Upload Excel":
    up = st.sidebar.file_uploader("Workbook (.xlsx)", type=["xlsx"])
    if up is not None:
        try:
            base_data = load_upload(up.getvalue())
            ds_name = f"upload:{up.name}:{len(up.getvalue())}"
        except Exception as ex:  # noqa: BLE001
            st.sidebar.error(f"Could not read workbook: {ex}")
    if base_data is None:
        st.sidebar.info("Upload a workbook (use the template below). Showing MGL data meanwhile.")
        base_data, ds_name = load_builtin("MGL 24-month data (2024-26)"), "MGL 24-month data (2024-26)"
else:
    base_data = load_builtin(src_choice)

st.sidebar.download_button("⬇ Download sample-data template (.xlsx)", D.to_excel_bytes(load_builtin("MGL 24-month data (2024-26)")),
                           file_name="cgd_sample_data_template.xlsx", width="stretch")

# user edits from the Inputs tab (kept per dataset)
edits = st.session_state.setdefault("edits", {})
work = {k: (v.copy() if isinstance(v, pd.DataFrame) else dict(v)) for k, v in base_data.items()}
for k, v in edits.get(ds_name, {}).items():
    work[k] = v.copy()
S_ = work["settings"]
UNIT, SPU = S_["unit"], float(S_["scm_per_unit"])
UNIT_SHORT = UNIT.split("/")[0]
T_ALL = len(E.months_of(work))
LABELS = S_["month_labels"]

st.sidebar.markdown("### 2 · Scarcity scenario")
scen_opts = ["S1", "S2", "S3", "S4", "S5"]
scen = st.sidebar.selectbox("Scenario", scen_opts, format_func=lambda k: E.SCENARIOS[k]["title"], index=0)

st.sidebar.markdown("### 3 · Objective")
obj_default = 0 if S_.get("default_objective", "profit") == "profit" else 1
objective = st.sidebar.radio("Optimise for", ["profit", "cost"], index=obj_default, horizontal=True,
                             format_func=lambda x: {"profit": "Max regulated profit",
                                                    "cost": "Min cost (problem statement)"}[x])

st.sidebar.markdown("### 4 · Scenario levers")
lv = {}
lv["supply"] = st.sidebar.slider("Gas supply ×", 0.5, 1.5, 1.0, 0.05)
lv["demand"] = st.sidebar.slider("Demand ×", 0.5, 1.5, 1.0, 0.05)
lv["cap"] = st.sidebar.slider("All corridor capacity ×", 0.5, 1.5, 1.0, 0.05)
lv["cost"] = st.sidebar.slider("Transport cost ×", 0.5, 2.0, 1.0, 0.05)
lv["pen"] = st.sidebar.slider("Shortage penalty ×", 0.0, 3.0, 1.0, 0.1)
lv["price"] = st.sidebar.slider("Selling price ×", 0.7, 1.3, 1.0, 0.01)
lv["gascost"] = st.sidebar.slider("Gas purchase cost ×", 0.5, 2.0, 1.0, 0.05)
lv["svc_shift"] = st.sidebar.slider("Service-level shift (pts)", -20.0, 10.0, 0.0, 1.0,
                                    help="Moves every curtailable tier floor up/down. Domestic PNG stays non-curtailable.")
fsel = st.sidebar.selectbox("🎯 Required service level (all outputs)", SL_OPTS, index=0,
                            help="Minimum service level applied to every curtailable customer in all outputs. "
                                 "Tier-wise = policy floors from the Tiers table. Domestic PNG always stays at 100 %.")
lv["svc_all"] = None if fsel.startswith("Tier") else float(fsel[:-1]) / 100
lv["floor_pen"] = st.sidebar.number_input("Penalty for breaching a service floor (₹/SCM)", 0.0, 100000.0, 500.0, 50.0)
lv["mitigation"] = st.sidebar.checkbox("Allow mitigation levers (spot cargo, line-pack, virtual pipeline …)", value=False)
if T_ALL > 1:
    t_rng = st.sidebar.select_slider("Months", options=list(range(1, T_ALL + 1)), value=(1, T_ALL),
                                     format_func=lambda t: LABELS[t - 1] if t - 1 < len(LABELS) else f"M{t}")
else:
    t_rng = (1, 1)
lv["t_from"], lv["t_to"] = int(t_rng[0]), int(t_rng[1])
with st.sidebar.expander("Per-node demand ×"):
    lv["dem_node"] = {n: st.slider(f"{n}", 0.5, 1.5, 1.0, 0.05, key=f"dn_{n}") for n in work["nodes"]["Node"].astype(str)}
with st.sidebar.expander("Per-corridor capacity ×"):
    lv["cap_corr"] = {int(k): st.slider(f"Corridor {k}", 0.5, 1.5, 1.0, 0.05, key=f"cc_{k}")
                      for k in sorted(work["corridors"]["Corridor"].astype(int).unique())}
lv["dem_node"] = {k: v for k, v in lv["dem_node"].items() if v != 1.0}
lv["cap_corr"] = {k: v for k, v in lv["cap_corr"].items() if v != 1.0}

params = E.default_params(objective)
params.update(lv)
DATA = E.apply_scenario(work, scen)
HEAD = "Profit" if objective == "profit" else "Total cost"
st.sidebar.caption(f"Dataset: **{S_['name']}** · unit: {UNIT}")


def solve_now():
    with st.spinner("Solving LP with PuLP / CBC …"):
        return c_solve(DATA, params)


def need_ok(R):
    if R["status"] != "Optimal":
        st.error(f"Solver status: {R['status']}. Check the inputs (negative values, missing nodes or corridors).")
        st.stop()


def kpi_row(R):
    s = R["summary"]
    c = st.columns(6)
    if objective == "profit":
        c[0].metric("Profit (EBITDA)", money(s["Profit"], SPU))
        c[1].metric("Revenue", money(s["Revenue"], SPU))
        c[2].metric("Gas purchase cost", money(s["Gas_Cost"], SPU))
    else:
        c[0].metric("Total cost", money(s["Total_Cost"], SPU))
        c[1].metric("Transport", money(s["Transport_Cost"], SPU))
        c[2].metric("Shortage penalty", money(s["Shortage_Penalty"], SPU))
    c[3].metric(f"Total shortage ({UNIT_SHORT})", f"{s['Total_Shortage']:,.2f}")
    c[4].metric("Fill rate", pct(s["Fill_Rate"]))
    c[5].metric("Domestic PNG fill", pct(s.get("Fill_PNG Households", np.nan)))


# ======================================================================================
# Page: Home
# ======================================================================================
def shadow_summary(R):
    sh = R["shadow"]
    t = (sh[sh.Type.isin(["Source availability", "Corridor capacity"])]
         .groupby(["Type", "Item", "Name"], as_index=False)
         .agg(**{"Avg shadow (₹/SCM)": ("Shadow_Price", "mean"), "Max shadow (₹/SCM)": ("Shadow_Price", "max"),
                 "Months binding": ("Binding", "sum")}))
    return t.sort_values("Avg shadow (₹/SCM)", ascending=False).reset_index(drop=True)


def shadow_rec_text(t):
    if not len(t) or t["Avg shadow (₹/SCM)"].iloc[0] <= 1e-6:
        return "No supply or corridor limit is binding – adding gas or capacity would not change the plan."
    r = t.iloc[0]
    what = "buy more of this gas" if r.Type == "Source availability" else "add capacity on this corridor"
    return (f"<b>{r.Name}</b> is the most valuable limit: ₹{r['Avg shadow (₹/SCM)']:.2f}/SCM on average "
            f"(max ₹{r['Max shadow (₹/SCM)']:.2f}, binding {int(r['Months binding'])} months) – {what} first, "
            f"if it costs less than its shadow price.")


VERDICT_TXT = {"supplier": "🔴 Supplier-side scarcity", "mgl": "🔵 MGL-side scarcity (our problem)",
               "both": "🟠 Mixed (supplier + MGL)", "none": "🟢 No physical scarcity"}


def page_home():
    st.title(f"⛽ {C.TITLE}")
    st.markdown(f"#### {C.SUBTITLE}")
    st.markdown(f"<div style='font-size:1.05em;margin-bottom:6px'>{C.TITLE} = {C.ACRONYM_HTML}</div>", unsafe_allow_html=True)
    st.markdown(credits_html(), unsafe_allow_html=True)

    st.subheader("1 · Motivation")
    cols = st.columns(4)
    for col, (big, small) in zip(cols, C.MOTIVATION_TILES):
        col.metric(small, big)
    a, b = st.columns([3, 2])
    with a:
        st.markdown(C.MOTIVATION_BACKGROUND)
        st.markdown(C.MOTIVATION_OPPORTUNITY)
    with b:
        st.markdown("**Importance / business case**")
        x = st.columns(2)
        for i, (big, small) in enumerate(C.BUSINESS_TILES):
            x[i % 2].metric(small, big)
        for i, (t, d) in enumerate(C.BUSINESS_WHY, 1):
            st.markdown(f"**{i}. {t}** – {d}")
    st.markdown(C.MOTIVATION)
    st.caption(C.MOTIVATION_SRC)

    st.subheader("2 · Problem statement")
    st.markdown("**As given by the platform (project brief):**")
    st.markdown(f"> {C.PROBLEM_PLATFORM}")
    st.markdown("**Our project statement (what the model does):**")
    st.markdown(C.PROBLEM)

    st.subheader("3 · Objectives of the project")
    cols = st.columns(3)
    for i, (t, d) in enumerate(C.OBJECTIVES):
        with cols[i % 3]:
            st.markdown(f"**{i + 1}. {t}**  \n{d}")

    st.markdown("##### 3a · Shadow prices – what they tell us")
    cols = st.columns(4)
    for col, (t, d) in zip(cols, C.SHADOW_EXPLAINER):
        col.markdown(f"**{t}**  \n{d}")
    R = c_solve(DATA, params)
    if R["status"] == "Optimal":
        t = shadow_summary(R)
        st.caption(f"Live shadow prices – scenario **{E.SCENARIOS[scen]['title']}**, service level **{fsel}**")
        show(paint(t.style.format({"Avg shadow (₹/SCM)": "{:.2f}", "Max shadow (₹/SCM)": "{:.2f}"}),
                   good=[0] if t["Avg shadow (₹/SCM)"].iloc[0] > 1e-6 else []))
        rec(shadow_rec_text(t))

    st.markdown("##### 3b · Output of each scenario (click to select)")
    key = st.radio("Scenario", list(E.SCENARIOS), horizontal=True, label_visibility="collapsed",
                   format_func=lambda k: E.SCENARIOS[k]["title"].split(" (")[0])
    sc = E.SCENARIOS[key]
    st.markdown(f"**{sc['title']}** – {sc['problem']}")
    with st.spinner("Solving and diagnosing …"):
        dk = E.apply_scenario(work, key)
        Rk = c_solve(dk, params)
        dg = c_diag(dk, params)
    if Rk["status"] == "Optimal":
        s = Rk["summary"]
        c = st.columns(5)
        c[0].metric("Profit (EBITDA)" if objective == "profit" else "Total cost",
                    money(s["Profit"] if objective == "profit" else s["Total_Cost"], SPU))
        c[1].metric(f"Shortage ({UNIT_SHORT})", f"{s['Total_Shortage']:,.2f}")
        c[2].metric("Fill rate", pct(s["Fill_Rate"]))
        c[3].metric("Domestic PNG fill", pct(s.get("Fill_PNG Households", np.nan)))
        c[4].metric("Scarcity created by", VERDICT_TXT[dg["verdict"]].split(" ", 1)[1].replace(" scarcity", ""))
        tk = shadow_summary(Rk)
        side = {"supplier": "follow the supplier-side playbook (claim shortfall, replace gas at least cost, curtail I&C first)",
                "mgl": "fix MGL's own constraint (line-pack / virtual pipeline now, augment the bottleneck corridor next)",
                "both": "apply both playbooks", "none": "keep the current plan and maximise margin"}[dg["verdict"]]
        rec(f"{VERDICT_TXT[dg['verdict']]} – {side}. {shadow_rec_text(tk)} "
            f"See <i>Scarcity diagnosis & response</i> for the optimised plan.")

    st.subheader("4 · Sustainable Development Goals addressed")
    cols = st.columns(3)
    for i, (num, name, col, why, url) in enumerate(C.SDGS):
        with cols[i % 3]:
            st.markdown(
                f"<div style='border-left:8px solid {col};padding:8px 12px;margin-bottom:10px;"
                f"background:rgba(127,127,127,0.08);border-radius:6px'>"
                f"<b style='color:{col}'>SDG {num}</b> · <b>{name}</b><br><span style='font-size:0.9em'>{why}</span><br>"
                f"<a href='{url}' target='_blank'>UN SDG {num} ↗</a></div>", unsafe_allow_html=True)
    st.subheader("5 · How to use this simulator")
    st.markdown("""
1. **Simulator** – edit the inputs, move the sidebar levers and the **🎯 Required service level** dropdown, and see allocation, the control-tower network, corridors, shadow prices, service levels and sensitivity. Export everything to Excel.
2. **Scenarios (5)** – five real CGD scarcity situations; **Compare scenarios** – pick 2 or more and compare their optimised results side by side.
3. **Scarcity diagnosis & response** – find out whether a shortage comes from the **supplier (GAIL / LNG seller)** or from **MGL itself**, and get the optimised, regulation-compliant, profit-maximising response.
4. **Priority & regulations** – the curtailment order (domestic PNG is never cut) and a compliance check of the current plan.
5. **Future expansion & outlook** – scalability options, price escalation trend & forecast, uncertainties and the 2-year demand–supply outlook.
6. **Terminology** and **References** – plain-language glossary; PNGRB (incl. T4S), MoPNG, GAIL, MGL sources, SDGs and standard books.

Every output carries a green 💡 recommendation; recommended rows in tables are highlighted **green**.
""")
    st.info(C.DATA_NOTE)


# ======================================================================================
# Page: Model
# ======================================================================================
def page_model():
    st.title("🧮 Model & formulation")
    img = os.path.join(HERE, "assets", "problem_statement.jpg")
    if os.path.exists(img):
        with st.expander("Problem-statement poster (original formulation)", expanded=False):
            st.image(img, width="stretch")
    st.markdown("#### Index sets")
    st.markdown(r"""
- $t$ : months $\{1,\dots,T\}$ (12 for the poster data, 24 for MGL data)
- $s$ : gas sources / contracts at the city gate $G$ (APM, NWG, HP-HT, term RLNG, spot RLNG)
- $n$ : demand nodes $\{A, B, P1, P2, P3, P4, I1, I2\}$
- $k$ : corridors $\{1,2,3,4,5\}$; each corridor groups one or more pipe arcs $(j,n)$
""")
    st.markdown("#### Parameters")
    st.markdown(r"""
$A_{s,t}$ available (delivered) gas · $Q_{s,t}$ contracted gas · $D_{n,t}$ demand · $c_{jn}$ transport cost (₹/SCM) ·
$u_k$ corridor capacity · $f_{k,t}$ availability factor · $\alpha_n$ minimum service level · $p_n$ shortage penalty ·
$\pi_{n,t}$ selling price · $\gamma_{s,t}$ landed gas cost · $o$ operating cost/SCM · $e_{s,n}\in\{0,1\}$ eligibility
""")
    st.markdown("#### 1 · Problem-statement objective (min cost) — unchanged")
    st.latex(r"\min Z=\sum_{t=1}^{T}\Big(\sum_{(j,n)} c_{jn}\,x_{jn,t}+\sum_{n} p_n\,y_{n,t}\Big)")
    st.markdown("#### 2 · Extended objective (max regulated profit)")
    st.latex(r"\max \;\sum_{t}\Big[\sum_n (\pi_{n,t}-o)(D_{n,t}-y_{n,t})-\sum_{s,n}\gamma_{s,t}\,g_{s,n,t}-\sum_{(j,n)}c_{jn}x_{jn,t}-\sum_n p_n y_{n,t}-M\,v_{n,t}\Big]")
    st.markdown("#### Constraints")
    st.latex(r"\text{(1) Source availability}\quad \sum_n g_{s,n,t}\le A_{s,t}\qquad \forall s,t")
    st.latex(r"\text{(2) Node balance}\quad \sum_j x_{jn,t}-\sum_m x_{nm,t}+y_{n,t}=D_{n,t}\qquad \forall n,t")
    st.latex(r"\text{(3) Corridor capacity}\quad \sum_{(j,n)\in k}x_{jn,t}\le u_k f_{k,t}\qquad \forall k,t")
    st.latex(r"\text{(4) Service level}\quad \frac{D_{n,t}-y_{n,t}}{D_{n,t}}\ge \alpha_n\;\;(\text{soft: }+v_{n,t})\qquad \forall n,t")
    st.latex(r"\text{(5) Non-negativity}\quad x,\;y,\;g,\;v\ge 0")
    st.markdown("#### Regulatory extensions")
    st.latex(r"\text{(6) Gas accounting \& eligibility}\quad \sum_s g_{s,n,t}+y_{n,t}=D_{n,t},\qquad g_{s,n,t}=0 \text{ if } e_{s,n}=0")
    st.latex(r"\text{(7) Domestic first from APM}\quad \sum_{n\in PNG(D)} (g_{APM,n,t}+y_{n,t})\ge \min\big(A_{APM,t},\textstyle\sum_{n\in PNG(D)} D_{n,t}\big)")
    st.markdown(r"""
- **Domestic PNG** has $\alpha=100\%$ and is *non-curtailable* (very high breach penalty).
- **Take-or-pay:** unused contracted gas below the ToP % is paid for anyway.
- **Mitigation levers** (optional): emergency spot cargo, gas swap, line-pack/pressure uplift within MAOP (extra corridor capacity), virtual pipelines (cascades/LCNG) direct to nodes.
""")
    st.markdown("#### Scarcity diagnosis (supplier vs MGL)")
    st.markdown(r"""
The model is re-solved in *maximum-service* mode under four what-ifs: unlimited gas, unlimited corridors, both, and
*supplier delivers the full contract* ($A=Q$).
1. A Shapley split of the shortage between **gas** and **network** removes order bias.
2. The gas share is split into **Supplier** (contracted gas not delivered, $Q>A$) and **MGL procurement** (gas never contracted).

If ≥ 60 % of the shortage is supplier-caused, the verdict is *supplier-side*. If ≥ 60 % is MGL-caused, it is *MGL-side*. Otherwise both share the blame.
""")
    st.markdown("#### Shadow prices")
    st.markdown("Dual values from CBC show the change in objective per extra SCM of a constraint's right-hand side. "
                "For example, a corridor's shadow price is the ₹/SCM gain from one more SCM of capacity in that month.")

    st.markdown("#### Legend – symbols and where they are used in this website")
    R = c_solve(DATA, params)
    ex = {}
    try:
        I = R["I"]; t0 = I["T"][0]; s0 = I["S"][0]; n0 = I["N"][0]; k0 = I["K"][0]
        lab = LABELS[t0 - 1]
        ex = {
            "A": f"{s0} = {I['A'][(s0, t0)]:,.2f} ({lab})", "Q": f"{s0} = {I['C'][(s0, t0)]:,.2f} ({lab})",
            "D": f"{n0} = {I['D'][(n0, t0)]:,.2f} ({lab})", "c": f"C{k0} = ₹{[a[4] for a in I['arcs'] if a[1] == k0][0]:.2f}",
            "u": f"C{k0} = {I['U'][(k0, t0)]:,.2f} ({lab})",
            "f": f"C{k0} = {float(DATA['cap_factor'].set_index('Corridor').loc[k0, f'M{t0}']):.2f}",
            "alpha": ", ".join(f"{sec.split()[0]} {I['alpha'][n]:.0%}" for sec, n in
                               {I['sector'][n]: n for n in I['N']}.items()),
            "p": ", ".join(f"{sec.split()[0]} ₹{I['pen'][n]:.0f}" for sec, n in {I['sector'][n]: n for n in I['N']}.items()),
            "pi": f"{I['sector'][n0]} ₹{I['price'][(n0, t0)]:.2f}", "gamma": f"{s0} ₹{I['GC'][(s0, t0)]:.2f}",
            "o": f"₹{I['opex']:.2f}/SCM",
        }
        if R["status"] == "Optimal":
            fl = R["flows"]; ex["x"] = f"C{k0} total = {fl[(fl.Month == t0) & (fl.Corridor == k0)].Flow.sum():,.2f} ({lab})"
            ex["y"] = f"total = {R['summary']['Total_Shortage']:,.2f}"
            ex["g"] = f"{s0} used = {R['sources'][R['sources'].Source == s0].Used.sum():,.2f}"
            ex["v"] = f"total = {R['summary']['Floor_Violation']:,.2f}"
            tt = shadow_summary(R).iloc[0]
            ex["lam"] = f"{tt.Name}: ₹{tt['Avg shadow (₹/SCM)']:.2f}/SCM"
    except Exception:  # noqa: BLE001
        pass
    leg = pd.DataFrame([
        ("t", "Month index", "–", "All month axes; sidebar 'Months'", LABELS[0] + " … " + LABELS[-1]),
        ("s", "Gas source / contract (APM, NWG, HP-HT, RLNG)", "–", "Inputs → Sources; Diagnosis (supplier shortfall)", ""),
        ("n", "Demand node (A, B, P1–P4, I1, I2)", "–", "Inputs → Nodes; Network diagram boxes", ""),
        ("k", "Corridor (1–5)", "–", "Inputs → Corridors; Corridors tab; Network labels", ""),
        ("A₍s,t₎", "Gas available / delivered by supplier", UNIT, "Inputs → Supply; S2, S3 shocks; Diagnosis", ex.get("A", "")),
        ("Q₍s,t₎", "Contracted / allocated gas", UNIT, "Inputs → Contract; supplier vs MGL attribution", ex.get("Q", "")),
        ("D₍n,t₎", "Demand at node", UNIT, "Inputs → Demand; S5 surge; Results", ex.get("D", "")),
        ("c₍jn₎", "Transport cost on a pipe arc", "₹/SCM", "Inputs → Corridors; Network labels; Transport KPI", ex.get("c", "")),
        ("u_k", "Corridor capacity", UNIT, "Inputs → Corridors; Corridors tab; Shadow prices", ex.get("u", "")),
        ("f₍k,t₎", "Corridor availability factor (outage)", "0–1", "Inputs → Corridor availability; S4 outage", ex.get("f", "")),
        ("α_n", "Minimum service level (floor)", "%", "Tiers; 🎯 Required service level; Service-level tab", ex.get("alpha", "")),
        ("p_n", "Shortage penalty", "₹/SCM", "Tiers; Cost objective; Shortage penalty KPI", ex.get("p", "")),
        ("π₍n,t₎", "Net selling price", "₹/SCM", "Inputs → Prices; Profitability tab", ex.get("pi", "")),
        ("γ₍s,t₎", "Landed gas cost", "₹/SCM", "Inputs → Gas cost; S3 price spike; Profitability", ex.get("gamma", "")),
        ("o", "Operating cost per SCM delivered", "₹/SCM", "Profit objective; EBITDA/SCM", ex.get("o", "")),
        ("e₍s,n₎", "Eligibility of source for sector (APM only PNG(D)/CNG(T))", "0/1", "Inputs → Sources (Eligible); Priority page", ""),
        ("x₍jn,t₎", "Decision: gas flow on arc", UNIT, "Results; Network diagram (line width); Corridors", ex.get("x", "")),
        ("y₍n,t₎", "Decision: shortage (unmet demand)", UNIT, "Results (shortage charts); Diagnosis", ex.get("y", "")),
        ("g₍s,n,t₎", "Decision: gas of source s allotted to node n", UNIT, "Results → sourcing mix; Profitability", ex.get("g", "")),
        ("v₍n,t₎", "Decision: breach below service floor", UNIT, "Compliance tables; Service-level tab", ex.get("v", "")),
        ("λ (dual)", "Shadow price of a constraint", "₹/SCM", "Shadow-price tab; Home 3a; Diagnosis 'invest first'", ex.get("lam", "")),
    ], columns=["Symbol", "Meaning", "Unit", "Where it is used in this website", f"Example – {E.SCENARIOS[scen]['title'].split(' · ')[0]}"])
    show(leg)


    # -----------------------------------------------------------------------------
    # 3 · Scenario-by-scenario analysis using the actual engine.py implementation
    # -----------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("3 · Scenario analysis and formulation-based calculations")
    st.info(
        "Each scenario below is applied to the selected dataset, the LP is rebuilt and "
        "PuLP/CBC is run again using the current objective, sidebar levers and selected months. "
        "The displayed allocation, shortage and financial values are solver outputs—not values "
        "estimated by multiplying the baseline result."
    )

    st.markdown("#### 3.1 · Effective inputs prepared by the model")
    st.markdown(
        "For each selected month, `engine.prepare()` constructs the parameters used by the LP. "
        "The scenario factors are applied to the underlying dataset before these effective inputs are prepared."
    )
    st.latex(r"A_{s,t}=Supply_{s,t}\times m_{supply}\times m_{source,s}")
    st.latex(r"C_{s,t}=Contract_{s,t}\times m_{supply}\times m_{source,s}\quad\text{(scenario shocks do not edit the Contract sheet)}")
    st.latex(r"D_{n,t}=Demand_{n,t}\times m_{demand}\times m_{node,n}")
    st.latex(r"GC_{s,t}=SourceCost_{s,t}\times m_{gascost}")
    st.latex(r"U_{k,t}=BaseCapacity_k\times m_{cap}\times m_{corridor,k}\times f_{k,t}")
    st.caption(
        "A = source availability; C = contract quantity; D = node demand; GC = landed source cost; "
        "U = effective corridor capacity. The m terms are the current sidebar levers."
    )

    st.markdown("#### 3.2 · Linear programme actually constructed by engine.py")
    st.markdown(
        "The following is the implementation-aligned formulation used for the scenario runs. "
        "It should be used to interpret the calculated outputs, rather than treating the poster-level "
        "formulation above as a complete description of every implementation detail."
    )
    st.markdown("**Decision variables**")
    st.markdown(
        "`x[a,t]` = flow on network arc; `g[s,n,t]` = source-to-node allocation accounting; "
        "`y[n,t]` = unmet demand; `v[n,t]` = service-floor breach; `u[s,t]` = take-or-pay shortfall; "
        "`z[i,k,t]` = enabled capacity uplift; `w[i,n,t]` = enabled virtual delivery."
    )
    st.latex(r"\sum_{n:(s,n,t)\ eligible}g_{s,n,t}\leq A_{s,t}\qquad\forall s,t")
    st.latex(r"\sum_{s:(s,n,t)\ eligible}g_{s,n,t}+y_{n,t}=D_{n,t}\qquad\forall n,t")
    st.latex(r"\sum_{a:\,to(a)=n}x_{a,t}-\sum_{a:\,from(a)=n}x_{a,t}+\sum_iw_{i,n,t}+y_{n,t}=D_{n,t}\qquad\forall n,t")
    st.latex(r"\sum_{a\in k}x_{a,t}-\sum_i z_{i,k,t}\leq U_{k,t}\qquad\forall k,t")
    st.latex(r"y_{n,t}-v_{n,t}\leq(1-\alpha_n)D_{n,t}\qquad\forall n,t")
    st.latex(r"u_{s,t}+\sum_{n:(s,n,t)\ eligible}g_{s,n,t}\geq\tau_s\min(C_{s,t},A_{s,t})")
    st.latex(r"\sum_{n:\,sector(n)=h_s,\ e_{s,n}=1}(g_{s,n,t}+y_{n,t})\geq\min\!\left(A_{s,t},\sum_{n:\,sector(n)=h_s,\ e_{s,n}=1}D_{n,t}\right)\quad\text{when configured}")
    st.markdown(
        "`y` is bounded between zero and demand. All decision variables are non-negative. "
        "The priority-sector expression above is the coded accounting inequality: because `y` is "
        "included on its left side, it must **not** be described as a guarantee that the priority-sector "
        "gas quantity is physically delivered."
    )

    st.markdown("**Objective selected in the sidebar**")
    st.latex(r"Z_{cost}=\sum_{a,t}c_a x_{a,t}+\sum_{n,t}p_n y_{n,t}+\sum_{n,t}q_n v_{n,t}+C_{mit}+10^{-4}\sum_{s,n,t}GC_{s,t}g_{s,n,t}")
    st.latex(r"Z_{profit,loss}=\sum_{n,t}(\pi_{n,t}-o)y_{n,t}+\sum_{s,n,t}GC_{s,t}g_{s,n,t}+\sum_{s,t}GC_{s,t}u_{s,t}+\sum_{a,t}c_a x_{a,t}+C_{mit}+\sum_{n,t}p_ny_{n,t}+\sum_{n,t}q_nv_{n,t}")
    st.caption(
        "The profit option is solved as a minimisation of lost contribution plus costs and penalties; "
        "this is equivalent to maximising delivered contribution less those costs, up to a constant. "
        "In cost mode, gas purchase cost has a 0.0001 weight and take-or-pay cost is not included in that objective. "
        "qₙ is the configured floor-breach penalty (the higher non-curtailable penalty is used for non-curtailable nodes); "
        "Cₘᵢₜ contains capacity-uplift and virtual-delivery costs."
    )

    # Prepare the same unshocked inputs once. Each scenario's solved result contains its own
    # prepared instance (R['I']), so the deltas below compare the exact LP inputs.
    _scenario_base_I = E.prepare(work, params)
    _scenario_runs = {}
    with st.spinner("Applying S1–S5 and solving the five scenario LPs …"):
        for _scenario_key in E.SCENARIOS:
            _scenario_data = E.apply_scenario(work, _scenario_key)
            try:
                _scenario_result = c_solve(_scenario_data, params)
            except Exception as _solve_error:  # noqa: BLE001
                _scenario_result = {
                    "status": f"Error: {type(_solve_error).__name__}",
                    "error": str(_solve_error),
                    "I": E.prepare(_scenario_data, params),
                }
            _scenario_runs[_scenario_key] = (_scenario_data, _scenario_result)

    def _scenario_period_label(_t):
        _labels = work["settings"].get("month_labels", [])
        return _labels[_t - 1] if 0 < _t <= len(_labels) else f"M{_t}"

    def _scenario_operation_table(_key):
        _rows = []
        _T = len(E.months_of(work))
        _from = int(params.get("t_from", 1))
        _to = int(params.get("t_to") or _T)
        for _op in E.SCENARIOS[_key].get("ops", []):
            _kind = _op["kind"]
            _idx = E._window(_T, _op["window"])
            _active_idx = [t for t in _idx if _from <= t <= _to]
            _periods = ", ".join(_scenario_period_label(t) for t in _active_idx) or "Outside selected solve horizon"
            if _kind in ("supply", "cost"):
                _tbl = "supply" if _kind == "supply" else "source_cost"
                _ids = work[_tbl]["Source"].astype(str).tolist()
                _hits = [s for s in _ids if s in _op["match"]]
                if not _hits and len(_ids) == 1 and "G" in _op["match"]:
                    _hits = _ids
                _target = ", ".join(_hits) if _hits else "No matching source ID in this dataset"
                _parameter = "Source availability A[s,t]" if _kind == "supply" else "Landed source cost GC[s,t]"
                _equation = "A := A × factor" if _kind == "supply" else "GC := GC × factor"
            elif _kind == "cap":
                _ids = work["cap_factor"]["Corridor"].astype(int).tolist()
                _hits = [str(k) for k in _ids if k in _op["match"]]
                _target = "Corridor(s) " + ", ".join(_hits) if _hits else "No matching corridor in this dataset"
                _parameter = "Corridor availability factor f[k,t]"
                _equation = "f := f × factor; therefore U := U × factor"
            else:
                _sectors = work["nodes"][work["nodes"]["Sector"].isin(_op["match"])]
                _target = ", ".join(_sectors["Node"].astype(str).tolist()) or "No matching sector/node in this dataset"
                _parameter = "Node demand D[n,t]"
                _equation = "D := D × factor"
            _rows.append({
                "Input changed": _parameter,
                "Matched target(s)": _target,
                "Scenario factor": f"× {_op['factor']:.2f}",
                "Formula applied": _equation,
                "Affected periods in selected solve": _periods,
            })
        if not _rows:
            _rows.append({
                "Input changed": "No additional scenario shock",
                "Matched target(s)": "All selected sources, nodes and corridors remain at dataset values",
                "Scenario factor": "× 1.00",
                "Formula applied": "Baseline inputs are passed to engine.prepare()",
                "Affected periods in selected solve": "All selected months",
            })
        return pd.DataFrame(_rows)

    def _scenario_parameter_deltas(_base_I, _case_I):
        _rows = []
        _specs = [
            ("A", "Source availability A[s,t]", UNIT),
            ("GC", "Landed source cost GC[s,t]", "₹/SCM"),
            ("D", "Node demand D[n,t]", UNIT),
            ("U", "Effective corridor capacity U[k,t]", UNIT),
        ]
        for _dict_name, _label, _unit in _specs:
            _before = _base_I[_dict_name]
            _after = _case_I[_dict_name]
            for _key in _before:
                _b = float(_before[_key])
                _a = float(_after.get(_key, _b))
                if abs(_a - _b) <= 1e-8:
                    continue
                _item, _t = _key
                if _dict_name in ("A", "GC"):
                    _entity = _case_I.get("src_names", {}).get(_item, str(_item))
                elif _dict_name == "D":
                    _entity = f"{_item} ({_case_I.get('sector', {}).get(_item, '')})"
                else:
                    _entity = f"Corridor {_item}"
                _rows.append({
                    "Prepared LP parameter": _label,
                    "Source / node / corridor": _entity,
                    "Period": _scenario_period_label(_t),
                    "Baseline value": _b,
                    "Scenario value": _a,
                    "Scenario ÷ baseline": (_a / _b) if abs(_b) > 1e-10 else np.nan,
                    "Unit": _unit,
                })
        return pd.DataFrame(_rows)

    _formulation_impact = {
        "S1": (
            "Reference run: no scenario multiplier is applied. The baseline values enter the source, "
            "allocation, network-balance, corridor and service-floor constraints unchanged."
        ),
        "S2": (
            "APM and NWG availability are reduced. This tightens the source-availability RHS A[s,t]. "
            "For affected sources, the take-or-pay RHS uses τ×min(C,A), so it can also change; the "
            "configured source-priority RHS can change with A. The contract quantity C itself is not "
            "multiplied by the scenario factor. The LP then re-optimises g, y and network flows."
        ),
        "S3": (
            "Term RLNG and spot RLNG availability are reduced, tightening Σg≤A. Their landed costs "
            "GC also rise, changing the gas-cost terms in the objective and, in profit mode, the "
            "take-or-pay shortfall cost. In cost mode, gas cost retains its coded 0.0001 objective weight. "
            "The contract sheet C is not directly changed by the scenario."
        ),
        "S4": (
            "The availability factor f[k,t] falls for the selected corridors, so effective capacity "
            "U[k,t] falls in Σx−Σz≤U. If capacity-uplift mitigation is enabled, its configured upper "
            "bound is also calculated from the reduced U. Source availability and node demand are not "
            "directly changed by S4."
        ),
        "S5": (
            "CNG, industrial and commercial demand increases, changing D[n,t] in both the source-"
            "allocation balance and network-node balance, the service-floor RHS, the shortage upper "
            "bound and any configured priority-sector RHS. Spot RLNG availability also falls, tightening "
            "its source-availability constraint and potentially changing its take-or-pay RHS. In profit "
            "mode, changed shortages also affect lost contribution (π−o)y."
        ),
    }

    _base_result = _scenario_runs["S1"][1]
    _base_summary = _base_result.get("summary", {}) if _base_result.get("status") == "Optimal" else {}

    st.markdown("#### 3.3 · Results for each scenario — input change first, solver calculation second")
    st.caption(
        f"Dataset: {S_['name']} · Objective: {objective} · Selected solve months: "
        f"{_scenario_period_label(params.get('t_from', 1))} to {_scenario_period_label(params.get('t_to') or len(E.months_of(work)))} · "
        f"Mitigation: {'ON' if params.get('mitigation') else 'OFF'}. "
        "Scenario windows are calculated as fractions of the selected dataset horizon by engine._window; "
        "they are not fixed calendar dates."
    )

    for _key, _scenario in E.SCENARIOS.items():
        with st.expander(_scenario["title"], expanded=(_key == scen)):
            st.markdown(_scenario["problem"])
            st.caption("This is a modeled stress-test case. Its scenario label does not establish that the event occurred in the selected dataset period.")

            st.markdown("**A. Scenario transformation applied to the input data**")
            show(_scenario_operation_table(_key))

            _case_data, _case_result = _scenario_runs[_key]
            _case_I = _case_result["I"]
            st.markdown("**B. Exact prepared-parameter changes entering the LP**")
            _delta = _scenario_parameter_deltas(_scenario_base_I, _case_I)
            if len(_delta):
                show(_delta.style.format({
                    "Baseline value": "{:,.4f}",
                    "Scenario value": "{:,.4f}",
                    "Scenario ÷ baseline": "{:.3f}x",
                }, na_rep="—"))
            else:
                st.caption("No scenario-driven change was found in the selected solve horizon for this dataset. Check whether the scenario's target source IDs, node sectors or corridor IDs exist in the selected dataset.")

            st.markdown("**C. How the changed inputs enter the formulation**")
            st.write(_formulation_impact[_key])
            if _key == "S1":
                st.latex(r"A'=A,\quad D'=D,\quad GC'=GC,\quad U'=U")
            elif _key == "S2":
                st.latex(r"A'_{s,t}=0.75A_{s,t}\ (s\ matched\ to\ APM/G);\quad A'_{NWG,t}=0.60A_{NWG,t}\quad\Rightarrow\quad\sum_ng_{s,n,t}\leq A'_{s,t}")
                st.latex(r"u_{s,t}+\sum_ng_{s,n,t}\geq\tau_s\min(C_{s,t},A'_{s,t})")
            elif _key == "S3":
                st.latex(r"A'_{RLNG_T,t}=0.60A_{RLNG_T,t};\quad A'_{RLNG_S,t}=0.45A_{RLNG_S,t}")
                st.latex(r"GC'_{RLNG_T,t}=1.25GC_{RLNG_T,t};\quad GC'_{RLNG_S,t}=1.70GC_{RLNG_S,t}")
            elif _key == "S4":
                st.latex(r"U'_{k,t}=U_{k,t}\times f^{scenario}_{k,t}\quad\Rightarrow\quad\sum_{a\in k}x_{a,t}-\sum_i z_{i,k,t}\leq U'_{k,t}")
            elif _key == "S5":
                st.latex(r"D'_{CNG,n,t}=1.10D_{n,t};\quad D'_{I\&C,n,t}=1.15D_{n,t};\quad A'_{RLNG_S,t}=0.80A_{RLNG_S,t}")

            st.markdown("**D. Re-optimised LP result (current dataset and settings)**")
            if _case_result["status"] != "Optimal":
                _error_detail = _case_result.get("error", "")
                st.warning(
                    f"CBC did not return an optimal solution for this case (status: {_case_result['status']}). "
                    "No allocation, shortage or financial KPI is reported as an optimal result for this scenario. "
                    + (f"Solver detail: {_error_detail}" if _error_detail else "")
                )
                continue

            _s = _case_result["summary"]
            _served = _s["Total_Demand"] - _s["Total_Shortage"]
            _cols = st.columns(6)
            _cols[0].metric(f"Demand ({UNIT})", f"{_s['Total_Demand']:,.2f}")
            _cols[1].metric(f"Served ({UNIT})", f"{_served:,.2f}")
            _cols[2].metric(f"Shortage ({UNIT})", f"{_s['Total_Shortage']:,.2f}")
            _cols[3].metric("Network fill rate", f"{_s['Fill_Rate']:.2%}")
            _cols[4].metric("Profit KPI", money(_s["Profit"], SPU))
            _cols[5].metric("Minimised LP objective", money(_s["Objective"], SPU))

            st.caption(
                "Calculations: served = Σ(D−y); total shortage = Σy; fill rate = 100×served/total demand. "
                "Profit KPI = revenue − gas cost − take-or-pay cost − transport − mitigation − OPEX. "
                "The minimised LP objective is not the same as the Profit KPI: in profit mode it is lost "
                "contribution plus cost and penalty terms; in cost mode it is transport + shortage penalty "
                "+ service-floor penalty + mitigation + 0.0001×gas cost. Reported Total_Cost = transport "
                "+ shortage penalty + service-floor penalty + mitigation; it excludes gas purchase cost, "
                "take-or-pay cost and OPEX, so it is not a full economic-cost total."
            )

            _components = pd.DataFrame([
                ("Revenue", _s["Revenue"]),
                ("Gas purchase cost", _s["Gas_Cost"]),
                ("Take-or-pay cost", _s["TakeOrPay_Cost"]),
                ("Transport cost", _s["Transport_Cost"]),
                ("Mitigation cost", _s["Mitigation_Cost"]),
                ("Operating cost (OPEX)", _s["Opex"]),
                ("Shortage penalty (objective term)", _s["Shortage_Penalty"]),
                ("Service-floor penalty (objective term)", _s["Floor_Penalty"]),
                ("Profit KPI", _s["Profit"]),
                ("Reported Total_Cost KPI", _s["Total_Cost"]),
            ], columns=["Calculated component", "Model value (₹ × volume unit)"])
            _components["Display value"] = _components["Model value (₹ × volume unit)"].apply(lambda v: money(v, SPU))
            show(_components[["Calculated component", "Display value"]])

            if _key != "S1" and _base_summary:
                _d_short = _s["Total_Shortage"] - _base_summary["Total_Shortage"]
                _d_fill_pp = (_s["Fill_Rate"] - _base_summary["Fill_Rate"]) * 100
                _d_profit = _s["Profit"] - _base_summary["Profit"]
                st.markdown(
                    f"**Change versus S1:** shortage {_d_short:+,.2f} {UNIT}; "
                    f"fill rate {_d_fill_pp:+.2f} percentage points; "
                    f"Profit KPI {money(_d_profit, SPU)}."
                )

            st.markdown("**Node-level allocation and shortage calculated by the solver**")
            _node = (_case_result["deliveries"].groupby(["Node", "Sector"], as_index=False)
                     .agg(Demand=("Demand", "sum"), Delivered=("Delivered", "sum"), Shortage=("Shortage", "sum")))
            _node["Fill rate"] = np.where(_node["Demand"] > 0, _node["Delivered"] / _node["Demand"], 1.0)
            show(_node.style.format({"Demand": "{:,.2f}", "Delivered": "{:,.2f}", "Shortage": "{:,.2f}", "Fill rate": "{:.2%}"}))

            st.markdown("**Source utilisation and contracted-supply shortfall**")
            _src = (_case_result["sources"].groupby("Source", as_index=False)
                    .agg(Contract=("Contract", "sum"), Available=("Available", "sum"), Used=("Used", "sum"),
                         Shortfall_vs_Contract=("Shortfall_vs_Contract", "sum"), ToP_Unused=("ToP_Unused", "sum")))
            _src["Source name"] = _src["Source"].map(_case_I.get("src_names", {})).fillna(_src["Source"])
            show(_src[["Source", "Source name", "Contract", "Available", "Used", "Shortfall_vs_Contract", "ToP_Unused"]].style.format({
                "Contract": "{:,.2f}", "Available": "{:,.2f}", "Used": "{:,.2f}",
                "Shortfall_vs_Contract": "{:,.2f}", "ToP_Unused": "{:,.2f}"
            }))

            st.markdown("**Corridor flow and utilisation**")
            _corr = (_case_result["util"].groupby("Corridor", as_index=False)
                     .agg(Flow=("Flow", "sum"), Available_Capacity=("Capacity", "sum"),
                          Capacity_Uplift=("Uplift", "sum")))
            _corr["Utilisation"] = np.where(_corr["Available_Capacity"] > 0,
                                             _corr["Flow"] / _corr["Available_Capacity"], 0.0)
            show(_corr.style.format({"Flow": "{:,.2f}", "Available_Capacity": "{:,.2f}",
                                     "Capacity_Uplift": "{:,.2f}", "Utilisation": "{:.2%}"}))
            st.caption(
                "Corridor utilisation above uses Flow ÷ the effective base capacity U reported by the engine; "
                "capacity uplift z is shown separately. Because the current engine stores U and uplift separately "
                "in this KPI table, utilisation can exceed 100% when uplift is used."
            )

    st.markdown("#### 3.4 · Important model boundary")
    st.warning(
        "The current engine enforces source-availability constraints and source-allocation accounting "
        "(g variables) separately from physical network-arc flow and node-balance constraints (x variables). "
        "Both sets share demand and shortage variables, but there is no source-specific injection-to-arc "
        "coupling constraint. Therefore the results are an integrated allocation/network-capacity decision "
        "support model, but not a fully source-traced hydraulic or pipeline-flow simulation."
    )
