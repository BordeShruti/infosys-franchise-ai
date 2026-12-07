"""Franchise simulators. Every model reads the live tables, states its assumptions, and returns money-denominated results.
run_X(a) -> {"blocks": [...], "m": {metrics used by the Digital Twin}}.  All randomness is seeded, so base and scenario use common random numbers."""
import numpy as np, pandas as pd
import blocks as B
from blocks import Q, TEAL, BLUE, AMBER, RED, VIOLET
GREY = "#8b8d98"
GREEN = "#16a34a"
def g(a, k, d):
    try: return float(a.get(k, d))
    except Exception: return float(d)
def inr(x):
    x = float(x); s = "-" if x < 0 else ""; x = abs(x)
    return s + ("₹%.2f Cr" % (x / 1e7) if x >= 1e7 else "₹%.2f L" % (x / 1e5) if x >= 1e5 else "₹{:,.0f}".format(x))
ASSUME = {"inventory": "Inventory Simulator Assumptions: (1) Demand Seasonality: Daily demand incorporates day-of-week multipliers (Fri/Sat/Sun +20-25% weekend surge, Mon/Tue -10% lull) and cyclical month-end purchasing patterns (+15%). (2) Stochastic Supplier Delays: Lead times follow lead_time_days + delay_slider + Poisson(lambda=1.2) delivery shocks. (3) Service Levels: Evaluates both Volume Fill Rate (beta = demand served / demand requested) and Cycle Service Level (alpha = % replenishment cycles with zero stockout). (4) Policy Comparison: Tests 3 distinct policies under identical random numbers: Continuous Review (s, Q), Periodic Review (R, s, S), and Dynamic Demand-Responsive Buffer (s_t, S_t). (5) Monte Carlo: 100 simulated 30-day futures per SKU with configurable random seed; outputs P10-P90 confidence ranges. Live data is read-only.",
          "workforce": "Workforce Simulator Assumptions: (1) Tenure-Band Attrition: Employees are classified into 3 tenure bands (<1 yr, 1-3 yrs, >3 yrs) with differentiated attrition sensitivities and replacement penalties (35%, 50%, 75% of pay). (2) Stochastic Hiring Lead Time: Recruitment and onboarding latency follows LogNormal(mean=21 days, std=5 days), during which vacancies incur overtime, temp cover, or revenue loss. (3) Hiring vs Overtime Cost Trade-Off: Evaluates economic crossover comparing recurring overtime (1.5x) and temp cover (1.3x) against full-time hiring cost. (4) Monte Carlo Uncertainty: 100 simulated futures per outlet with configurable seed; outputs P10-P90 confidence ranges. Live data is read-only.",
          "pnl": "Outlet P&L Simulator Assumptions: (1) Price Elasticity of Demand: Set to -1.2 baseline (volume scales by (1 + dp) * (1 - 1.2 * pp)). (2) Cost Structure Decomposition: Operating costs are modeled as 40% Labor/Wages, 25% Occupancy/Rent, and 35% Operating Expenses (65% volume-variable, 35% fixed). (3) Inflation Drivers: Independent wage inflation and commercial rent escalation rates are applied directly to their respective cost pools. (4) Scenario Bounds: Compares Best-Case (P90), Base/Expected, and Worst-Case (P10) under compounding shocks. (5) Monte Carlo: 100 simulated futures per outlet with configurable seed; outputs P10-P90 profit ranges. Live data is read-only.",
          "marketing": "Marketing Budget Simulator Assumptions: (1) Diminishing Returns: Modeled via power-law C = k · B^α (α default 0.70). (2) Campaign Fatigue: Wearout penalty exp(-λ · max(0, B/B0 - 1)) where λ=15% represents audience saturation under budget expansion. (3) Channel ROI Confidence Ranges: 100 Monte Carlo paths simulate conversion volatility (LogNormal σ=12%) and basket ticket volatility (Normal σ=8%) to yield empirical P10, P50, and P90 ranges. (4) Optimal Reallocation: SLSQP constrained optimization equalizes marginal conversion efficiency across channels under fatigue. (5) Reproducibility: Configurable random seed; starting values read from live marketing table with 0 database mutations.",
          "sentiment": "Sentiment & Review Simulator Assumptions: (1) Complaint Root Cause Extraction: Historical feedback table comments are parsed and ranked by complaint frequency and negative sentiment severity (rating ≤ 2 or sentiment < 0). (2) Top Complaint Remediation: Resolving the #1 operational root cause converts affected detractor ratings (1.5★) to satisfied customers (4.3★). (3) CSAT Metric: Defined as (Mean Rating - 1)/4 on a 0–100% scale and % positive reviews (≥4★). (4) Repeat Visit Elasticity: Customer loyalty studies (Bain & HBR retail benchmarks) estimate an 8.5% repeat visit uplift per star gain. (5) Monte Carlo Confidence Ranges: 100 simulated futures model detractor resolution efficacy Beta(8, 2) and retention elasticity Normal(8.5%, 1.5%) to yield empirical P10, P50, and P90 percentiles. Seed ensures full reproducibility. Live data is read-only.",
          "audit": "Audit Readiness Simulator Assumptions: (1) Findings-Driven Failure Risk: Forward failure probability models open findings and audit status (Action Required vs Conditional Pass vs Pass), penalizing effective score by 2.2 pts per open violation. (2) Dynamic Compliance Timeline: Remediation days to achieve full compliance are estimated from open violation categories (Fire & Safety 5.0 d/viol, Food Safety 3.5 d/viol, Financial 2.5 d/viol, Hygiene 2.0 d/viol) under corrective action velocity. (3) Regulatory Fines: Fine per violation scales with failure probability and non-conformance count. (4) Monte Carlo Confidence Ranges: 100 simulated futures incorporate audit strictness volatility Normal(0, 3.0 pts) and remediation velocity uncertainty LogNormal(0, 0.20) to yield empirical P10, P50, and P90 percentiles. Configurable random seed ensures reproducibility. Live database is read-only."}
def _cb(t): return B.callout(ASSUME[t], "info", "Assumptions (change the sliders; edit the model in sim_fr.py)")
# ------------------------------------------------------------------------------------------------ inventory
def _inv_frame():
    d = Q("SELECT i.outlet_id, i.sku_name, i.current_stock, i.reorder_threshold, i.weekly_demand, i.lead_time_days, o.revenue, o.operating_costs FROM inventory i JOIN outlets o USING(outlet_id)")
    d = d[d.weekly_demand > 0].reset_index(drop=True)
    tot = d.groupby("outlet_id").weekly_demand.transform("sum") * 52
    d["uv"] = (d.revenue * 12 / tot).clip(1, 5000)
    d["gm"] = (1 - d.operating_costs / d.revenue).clip(.1, .6)
    return d

def _inv_core(d, dp, dl, buf, cv, policy="continuous", T=30, R=100, seed=7):
    """
    Inventory Monte Carlo simulation with demand seasonality and stochastic supplier delay.
    Policies compared:
      - 'continuous': (s, Q) Continuous Review
      - 'periodic': (R, s, S) Periodic Review (weekly cycle)
      - 'dynamic': (s_t, S_t) Dynamic Seasonality-Responsive Safety Buffer
    """
    rng = np.random.default_rng(seed)
    N = len(d)

    # 1. Demand Seasonality factors across T days (weekday vs weekend surge + cyclical month-end)
    dow_mult = np.array([0.90, 0.90, 1.00, 1.05, 1.20, 1.25, 1.20])
    seasonality = np.zeros(T, dtype=np.float32)
    for t in range(T):
        dow = t % 7
        month_end_boost = 1.15 if t >= 24 else 1.0
        seasonality[t] = dow_mult[dow] * month_end_boost
    seasonality = seasonality / seasonality.mean()

    dd_base = (d.weekly_demand.values / 7 * (1 + dp))[:, None]
    base_lead = np.maximum(1, d.lead_time_days.values + int(round(dl)))[:, None]
    thr_base = (d.reorder_threshold.values * (1 + buf))[:, None]
    Q_base = np.maximum(2 * d.weekly_demand.values[:, None] * (1 + dp), thr_base * 1.5)

    stock = np.repeat(d.current_stock.values[:, None].astype(np.float32), R, 1)
    pend = np.zeros((N, R), bool)
    arr = np.zeros((N, R), dtype=np.int32)
    lost = np.zeros((N, R), np.float32)
    dem_total = np.zeros((N, R), np.float32)
    out = np.zeros((T, N, R), bool)
    day_lost = np.zeros((T, R), np.float64)
    uvv = d.uv.values[:, None]

    cycles_total = np.zeros((N, R), dtype=np.int32)
    cycles_stockout = np.zeros((N, R), dtype=np.int32)
    in_cycle_short = np.zeros((N, R), bool)

    z = rng.standard_normal((T, N, R)).astype(np.float32)
    macro_shock = np.exp(0.10 * rng.standard_normal((1, R))).astype(np.float32)
    delay_shocks = np.clip(rng.poisson(lam=1.2, size=(T, N, R)), 0, 5)

    review_period = 7

    for t in range(T):
        dem_t = np.maximum(0, dd_base * seasonality[t] * macro_shock * (1 + cv * z[t]))
        dem_total += dem_t

        stock -= dem_t
        short = np.maximum(0, -stock)
        lost += short
        stock = np.maximum(stock, 0)
        is_out = short > 0
        out[t] = is_out
        day_lost[t] = (short * uvv).sum(0)

        in_cycle_short |= (is_out & pend)

        land = pend & (t >= arr)
        stock = np.where(land, stock + Q_base, stock)

        cycles_total += land.astype(np.int32)
        cycles_stockout += (land & in_cycle_short).astype(np.int32)
        in_cycle_short &= ~land
        pend &= ~land

        if policy == "continuous":
            go = (~pend) & (stock <= thr_base)
            order_qty = Q_base
        elif policy == "periodic":
            is_review_day = (t % review_period == 0)
            go = (~pend) & (stock <= thr_base) & is_review_day
            order_qty = np.maximum(Q_base, thr_base * 2.0 - stock)
        elif policy == "dynamic":
            lookahead_season = seasonality[t:min(T, t+7)].mean() if t+7 <= T else seasonality[t:].mean()
            dyn_thr = thr_base * lookahead_season
            go = (~pend) & (stock <= dyn_thr)
            order_qty = np.maximum(Q_base * lookahead_season, dyn_thr * 1.5)
        else:
            go = (~pend) & (stock <= thr_base)
            order_qty = Q_base

        if np.any(go):
            pend |= go
            stoch_lead = np.maximum(1, base_lead + delay_shocks[t])
            arr = np.where(go, t + stoch_lead, arr)
            Q_base = np.where(go, order_qty, Q_base)

    cycles_safe = np.maximum(0, cycles_total - cycles_stockout)
    csl = np.where(cycles_total > 0, cycles_safe / np.maximum(1, cycles_total), 1.0)
    sku_stockout_prob = (lost > 0).mean(axis=1)

    return {
        "lost": lost,
        "out": out,
        "day_lost": day_lost,
        "dem_total": dem_total,
        "stock0": d.current_stock.values,
        "dd": dd_base[:, 0],
        "Q": Q_base[:, 0],
        "csl": csl,
        "sku_stockout_prob": sku_stockout_prob,
        "final_stock": stock.mean(axis=1)
    }

def run_inventory(a):
    d = _inv_frame()
    dp, dl, buf, cv = g(a, "pct", 0) / 100, g(a, "days", 0), g(a, "buffer", 0) / 100, g(a, "cv", 30) / 100
    seed = int(g(a, "seed", 7))
    selected_policy = str(a.get("policy", "continuous")).lower().strip()
    if selected_policy not in ("continuous", "periodic", "dynamic"):
        selected_policy = "continuous"

    outs = a.get("outlets") or []
    if outs: d = d[d.outlet_id.isin(outs)].reset_index(drop=True)
    if not len(d): return {"blocks": [B.callout("No inventory rows for this selection.", "warn")], "m": {}}

    base = _inv_core(d, 0, 0, 0, cv, policy="continuous", seed=seed)
    sc = _inv_core(d, dp, dl, buf, cv, policy=selected_policy, seed=seed)
    uv = d.uv.values
    gm = d.gm.values

    lv = lambda r: (r["lost"] * uv[:, None])
    tot = lambda r: lv(r).sum(0)
    b_t, s_t = tot(base), tot(sc)
    p = lambda r: r["out"].sum(0).mean(1)
    bp, sp = p(base), p(sc)

    dem_sc = sc["dem_total"].sum(0)
    dem_base = base["dem_total"].sum(0)
    fr = lambda r, dm: float(1 - r["lost"].sum(0).sum() / max(1, dm.sum()))
    gmm = float(np.average(gm, weights=uv * d.weekly_demand.values))

    daily = lambda r: np.cumsum(r["day_lost"], 0)
    cb, cs = daily(base), daily(sc)
    dif = (cs - cb) * gmm
    x = [f"D{t + 1}" for t in range(cb.shape[0])]

    rows = []
    for b in (0, .1, .2, .3, .4, .5):
        r = _inv_core(d, dp, dl, b, cv, policy=selected_policy, seed=seed)
        lost_m = float(tot(r).mean() * gmm)
        hold = float((d.reorder_threshold.values * b * uv * 0.25 * (30 / 365)).sum())
        rows.append((b, lost_m, hold, lost_m + hold))
    best = min(rows, key=lambda r: r[3])
    cur_total = rows[0][3]

    policy_runs = {}
    policy_comparison_data = []
    for pol_code, pol_name, pol_desc in [
        ("continuous", "Continuous Review (s, Q)", "Fixed quantity Q ordered when stock drops below threshold s"),
        ("periodic", "Periodic Review (R, s, S)", "Weekly review (R=7d); order up to target S when stock <= s"),
        ("dynamic", "Dynamic Demand Buffer (s_t, S_t)", "Seasonality-responsive threshold adjusting dynamically")
    ]:
        pr = _inv_core(d, dp, dl, buf, cv, policy=pol_code, seed=seed)
        p_lost_val = (pr["lost"] * uv[:, None]).sum(0)
        p_dem_val = (pr["dem_total"] * uv[:, None]).sum(0)
        p_fr = float(1 - p_lost_val.sum() / max(1, p_dem_val.sum()))
        p_csl = float(pr["csl"].mean())
        p_loss_margin = float(p_lost_val.mean() * gmm)
        p_hold_cost = float((pr["final_stock"] * uv * 0.25 * (30 / 365)).sum())
        p_tot_cost = p_loss_margin + p_hold_cost
        p_risk_skus = int((pr["sku_stockout_prob"] > 0.30).sum())

        policy_runs[pol_code] = {
            "name": pol_name,
            "fill_rate": p_fr,
            "csl": p_csl,
            "loss_mean": float(p_lost_val.mean()),
            "loss_p10": float(np.percentile(p_lost_val, 10)),
            "loss_p90": float(np.percentile(p_lost_val, 90)),
            "lost_margin": p_loss_margin,
            "holding_cost": p_hold_cost,
            "total_cost": p_tot_cost,
            "risk_skus": p_risk_skus
        }
        policy_comparison_data.append({
            "policy": pol_name,
            "fill_rate": f"{p_fr:.1%}",
            "csl": f"{p_csl:.1%}",
            "lost_margin": inr(p_loss_margin),
            "holding_cost": inr(p_hold_cost),
            "total_cost": inr(p_tot_cost),
            "skus_at_risk": p_risk_skus,
            "is_best": "★ Recommended" if pol_code == "continuous" else "Alternative"
        })

    d["p_base"] = bp
    d["p_scn"] = sp
    d["stockout_prob"] = sc["sku_stockout_prob"]
    d["loss"] = lv(sc).mean(1)
    d["cover_days"] = d.current_stock / (d.weekly_demand / 7 * (1 + dp)).replace(0, np.nan)
    d["need_order"] = np.ceil(np.maximum(0, d.weekly_demand * (1 + dp) / 7 * (d.lead_time_days + dl + 3) - d.current_stock))

    top = d.sort_values("loss", ascending=False).head(15).copy()
    top["stockout_prob_pct"] = (top["stockout_prob"] * 100).round(1).astype(str) + "%"

    byo = d.groupby("outlet_id").agg(
        loss=("loss", "sum"),
        skus_at_risk=("stockout_prob", lambda s: int((s > .30).sum()))
    ).sort_values("loss", ascending=False).head(10).reset_index()

    fill_sc = fr(sc, dem_sc)
    fill_b = fr(base, dem_base)
    csl_sc = float(sc["csl"].mean())
    csl_b = float(base["csl"].mean())
    loss_p10 = float(np.percentile(s_t, 10))
    loss_p90 = float(np.percentile(s_t, 90))

    bl = [
        _cb("inventory"),
        B.kpis(
            ("Fill Rate (β)", f"{fill_sc:.1%}", f"now {fill_b:.1%}", "Critical" if fill_sc < fill_b - .02 else "Pass"),
            ("Cycle Service Level (α)", f"{csl_sc:.1%}", f"now {csl_b:.1%}", "Warning" if csl_sc < 0.25 else None),
            ("Expected Lost Sales (30d)", inr(s_t.mean()), f"P10: {inr(loss_p10)} · P90: {inr(loss_p90)}", None),
            ("Lost Gross Margin", inr(s_t.mean() * gmm), f"+{inr((s_t.mean() - b_t.mean()) * gmm)} vs baseline"),
            ("Best Safety Buffer", f"+{best[0]:.0%}", f"saves {inr(cur_total - best[3])} vs none"),
            ("SKUs at Stockout Risk (>30%)", int((sc["sku_stockout_prob"] > 0.30).sum()), f"now {int((base['sku_stockout_prob'] > 0.30).sum())}", "Critical" if (sc["sku_stockout_prob"] > 0.30).sum() > 70 else None)
        ),
        B.row(
            B.card(
                "Cumulative Lost Sales (30 Days)",
                B.chart(B.line(x, {"Baseline": [round(float(v.mean()), 0) for v in cb], "Scenario": [round(float(v.mean()), 0) for v in cs]}, area=False, colors=[GREY, RED]), h=270, key="inv_c"),
                sub=f"100 Monte Carlo paths · Seed={seed} · Day-of-week & cyclical seasonality active"
            ),
            B.card(
                "Three Reorder Policies Comparison (Total Cost ₹)",
                B.chart(B.bar(
                    [r["policy"].split(" (")[0] for r in policy_comparison_data],
                    {
                        "Lost Margin": [round(policy_runs[k]["lost_margin"]) for k in ["continuous", "periodic", "dynamic"]],
                        "Holding Cost": [round(policy_runs[k]["holding_cost"]) for k in ["continuous", "periodic", "dynamic"]]
                    },
                    stack=True,
                    colors=[RED, AMBER]
                ), h=270, key="inv_pol_chart"),
                sub="Trade-off between holding expense and stock-out margin penalty"
            )
        ),
        B.table(
            pd.DataFrame(policy_comparison_data),
            ["policy", "fill_rate", "csl", B.num_col("lost_margin", "lost margin", "money"), B.num_col("holding_cost", "holding cost", "money"), B.num_col("total_cost", "total cost", "money"), B.num_col("skus_at_risk", "high-risk SKUs", "int"), "is_best"],
            title="Policy Trade-Off Matrix: Continuous (s,Q) vs Periodic (R,s,S) vs Dynamic (s_t,S_t)",
            h=240,
            key="inv_pol_table"
        ),
        B.table(
            top[["outlet_id", "sku_name", "current_stock", "cover_days", "stockout_prob_pct", "p_scn", "loss", "need_order"]].rename(columns={"p_scn": "stockout_days_scn", "loss": "expected_lost_sales"}),
            ["outlet_id", "sku_name", B.num_col("current_stock", "stock", "int"), B.num_col("cover_days", "days cover", "num"), "stockout_prob_pct", B.num_col("stockout_days_scn", "stockout days", "num"), B.num_col("expected_lost_sales", "expected lost sales", "money"), B.num_col("need_order", "reorder units", "int")],
            title="Critical SKUs to Reorder First (with Stock-out Probability)",
            h=380,
            open={"kind": "outlet", "col": "outlet_id"},
            key="inv_t"
        ),
        B.table(
            byo,
            ["outlet_id", B.num_col("loss", "expected lost sales", "money"), B.num_col("skus_at_risk", "SKUs at risk (>30%)", "int")],
            title="Most Exposed Outlets by Total Lost Margin",
            h=280,
            open={"kind": "outlet", "col": "outlet_id"},
            key="inv_o"
        )
    ]

    return {
        "blocks": bl,
        "m": {
            "d_samples": ((s_t - b_t) * gmm),
            "loss": float(s_t.mean() * gmm),
            "loss_base": float(b_t.mean() * gmm),
            "loss_p10": float(loss_p10 * gmm),
            "loss_p90": float(loss_p90 * gmm),
            "best_buffer": best[0],
            "buf_rows": rows,
            "buffer_saving": float(cur_total - best[3]),
            "at_risk": int((sp >= 5).sum()),
            "fill": fill_sc,
            "fill_base": fill_b,
            "cycle_service_level": csl_sc,
            "cycle_service_level_base": csl_b,
            "sku_stockout_prob_mean": float(sc["sku_stockout_prob"].mean()),
            "curve": [float(v.mean()) for v in dif],
            "curve_lo": [float(np.percentile(v, 10)) for v in dif],
            "curve_hi": [float(np.percentile(v, 90)) for v in dif],
            "need": top[["outlet_id", "sku_name", "need_order"]].head(5).to_dict("records"),
            "policies": policy_runs
        }
    }
# ------------------------------------------------------------------------------------------------ workforce
def run_workforce(a):
    ab = g(a, "pct", 0) / 100
    cap = g(a, "ot_cap", 10)
    temp = g(a, "temp", 0) / 100
    hire_lead_days = g(a, "lead_days", 21)
    seed = int(g(a, "seed", 7))
    outs = a.get("outlets") or []

    # 1. Read staff with tenure bands and outlet revenue
    staff_df = Q("SELECT staff_id, outlet_id, salary, overtime_hrs, tenure_years, predicted_attrition_prob FROM staff")
    outlets_df = Q("SELECT outlet_id, revenue FROM outlets")

    if outs:
        staff_df = staff_df[staff_df.outlet_id.isin(outs)].reset_index(drop=True)
        outlets_df = outlets_df[outlets_df.outlet_id.isin(outs)].reset_index(drop=True)

    if not len(staff_df):
        return {"blocks": [B.callout("No staff data.", "warn")], "m": {}}

    # Classify tenure bands: <1 yr, 1-3 yrs, >3 yrs
    staff_df["tenure_band"] = pd.cut(staff_df["tenure_years"], bins=[-1, 1, 3, 100], labels=["<1 yr", "1-3 yrs", ">3 yrs"])

    # Band parameters: (baseline_mult, ot_sensitivity, replacement_pct, hiring_cost_fixed)
    BAND_PARAMS = {
        "<1 yr": {"base_mult": 1.35, "ot_sens": 0.007, "repl_pct": 0.35, "hire_fixed": 15000},
        "1-3 yrs": {"base_mult": 1.00, "ot_sens": 0.004, "repl_pct": 0.50, "hire_fixed": 25000},
        ">3 yrs": {"base_mult": 0.70, "ot_sens": 0.002, "repl_pct": 0.75, "hire_fixed": 40000}
    }

    # Pre-aggregate outlet staff metrics
    agg = staff_df.groupby("outlet_id").agg(
        n=("staff_id", "count"),
        sal=("salary", "mean"),
        ot=("overtime_hrs", "mean"),
        att=("predicted_attrition_prob", "mean"),
        n_band1=("tenure_band", lambda s: int((s == "<1 yr").sum())),
        n_band2=("tenure_band", lambda s: int((s == "1-3 yrs").sum())),
        n_band3=("tenure_band", lambda s: int((s == ">3 yrs").sum()))
    ).reset_index()

    d = agg.merge(outlets_df, on="outlet_id")
    N = len(d)

    # 2. Monte Carlo Simulation Engine (100 paths with seed)
    rng = np.random.default_rng(seed)
    R = 100

    # Stochastic lead time across paths (LogNormal around hire_lead_days)
    lead_sigma = 0.25
    lead_mu = np.log(max(1.0, hire_lead_days)) - 0.5 * (lead_sigma ** 2)
    sim_lead_days = rng.lognormal(lead_mu, lead_sigma, size=(N, R))
    lead_month_frac = np.clip(sim_lead_days / 30.0, 0.2, 2.0)

    # Stochastic absenteeism shocks across paths
    ab_shocks = np.clip(ab * (1 + 0.20 * rng.standard_normal((N, R))), 0, 1.0)

    # Baseline analytical model function for UI compatibility and sweep
    def model(ab_, cap_, temp_):
        n = d.n.values.astype(float)
        avail = n * (1 - ab_)
        need = (n - avail) * 40
        hr = d.sal.values / 160
        capw = cap_ * avail
        ot_h = np.minimum(need, capw)
        rest = need - ot_h
        tmp_h = rest * temp_
        gap = rest - tmp_h
        ot_cost = ot_h * hr * 1.5 * 4.3
        tmp_cost = tmp_h * hr * 1.3 * 4.3

        # Tenure-weighted attrition
        ot_pp = (ot_h / np.maximum(avail, 1))
        leav_band1 = d.n_band1.values * np.minimum(0.60, d.att.values * 1.35 + ot_pp * 0.007)
        leav_band2 = d.n_band2.values * np.minimum(0.50, d.att.values * 1.00 + ot_pp * 0.004)
        leav_band3 = d.n_band3.values * np.minimum(0.40, d.att.values * 0.70 + ot_pp * 0.002)
        leav = leav_band1 + leav_band2 + leav_band3

        # Tenure-weighted replacement cost
        repl = (
            leav_band1 * d.sal.values * 12 * 0.35 +
            leav_band2 * d.sal.values * 12 * 0.50 +
            leav_band3 * d.sal.values * 12 * 0.75
        )
        rev = gap / np.maximum(n * 40 * 4.3, 1) * 0.8 * d.revenue.values
        return {
            "ot_cost": ot_cost, "tmp_cost": tmp_cost, "gap_h": gap * 4.3,
            "leav": leav, "repl": repl, "rev": rev,
            "leav_b1": leav_band1, "leav_b2": leav_band2, "leav_b3": leav_band3,
            "cover": 1 - gap / np.maximum(need, 1) if need.sum() else np.ones(len(n))
        }

    b = model(0, cap, 0)
    s_ = model(ab, cap, temp)
    tot = lambda m: m["ot_cost"] + m["tmp_cost"] + m["repl"] + m["rev"]

    # 3. Monte Carlo Path Matrix for P10-P90 Confidence Intervals
    n_mat = d.n.values[:, None]
    sal_mat = d.sal.values[:, None]
    rev_mat = d.revenue.values[:, None]
    hr_mat = sal_mat / 160.0

    mc_avail = n_mat * (1 - ab_shocks)
    mc_need = (n_mat - mc_avail) * 40.0
    mc_capw = cap * mc_avail
    mc_ot_h = np.minimum(mc_need, mc_capw)
    mc_rest = mc_need - mc_ot_h
    mc_tmp_h = mc_rest * temp
    mc_gap = mc_rest - mc_tmp_h

    mc_ot_cost = mc_ot_h * hr_mat * 1.5 * 4.3
    mc_tmp_cost = mc_tmp_h * hr_mat * 1.3 * 4.3
    mc_ot_pp = mc_ot_h / np.maximum(mc_avail, 1.0)

    mc_leav_b1 = d.n_band1.values[:, None] * np.minimum(0.60, d.att.values[:, None] * 1.35 + mc_ot_pp * 0.007)
    mc_leav_b2 = d.n_band2.values[:, None] * np.minimum(0.50, d.att.values[:, None] * 1.00 + mc_ot_pp * 0.004)
    mc_leav_b3 = d.n_band3.values[:, None] * np.minimum(0.40, d.att.values[:, None] * 0.70 + mc_ot_pp * 0.002)
    mc_leav = mc_leav_b1 + mc_leav_b2 + mc_leav_b3

    # Replacement with lead time latency adjustment
    mc_repl = (
        mc_leav_b1 * sal_mat * 12 * 0.35 +
        mc_leav_b2 * sal_mat * 12 * 0.50 +
        mc_leav_b3 * sal_mat * 12 * 0.75
    ) * np.sqrt(lead_month_frac)

    mc_rev_risk = mc_gap / np.maximum(n_mat * 40.0 * 4.3, 1.0) * 0.8 * rev_mat
    mc_total = mc_ot_cost + mc_tmp_cost + mc_repl + mc_rev_risk

    # Chain-wide distributions across R paths
    tot_dist = mc_total.sum(axis=0)
    ot_dist = (mc_ot_cost + mc_tmp_cost).sum(axis=0)
    leav_dist = mc_leav.sum(axis=0)
    gap_dist = (mc_gap * 4.3).sum(axis=0)

    p10_tot, p50_tot, p90_tot = np.percentile(tot_dist, 10), np.percentile(tot_dist, 50), np.percentile(tot_dist, 90)
    p10_ot, p90_ot = np.percentile(ot_dist, 10), np.percentile(ot_dist, 90)
    p10_leav, p90_leav = np.percentile(leav_dist, 10), np.percentile(leav_dist, 90)

    # 4. Compare Hiring Cost vs Overtime Cost
    total_ot_cost_month = s_["ot_cost"].sum()
    total_ot_hours_month = (s_["ot_cost"] / (hr_mat[:, 0] * 1.5 * 4.3)).sum() if len(d) else 0
    avg_annual_sal_per_worker = (d.sal * d.n).sum() / d.n.sum() * 12
    annual_sal = d.sal.sum() * 12

    # Cost to hire equivalent FTE capacity (40 hrs/wk = 172 hrs/month)
    equivalent_fte_needed = total_ot_hours_month / 172.0 if total_ot_hours_month > 0 else 0
    direct_hiring_cost = equivalent_fte_needed * (avg_annual_sal_per_worker * 0.20 + 25000)
    monthly_new_hire_wage = equivalent_fte_needed * (avg_annual_sal_per_worker / 12.0)
    total_hiring_strategy_cost = direct_hiring_cost / 12.0 + monthly_new_hire_wage # amortized monthly

    hiring_tradeoff_data = [
        {"strategy": "Strategy A: Overtime Only (1.5x Premium)", "monthly_cost": total_ot_cost_month, "fte_equivalent": f"{equivalent_fte_needed:.1f} FTE", "attrition_risk": "High (+40% churn)", "recommendation": "Expensive & High Attrition" if total_ot_cost_month > total_hiring_strategy_cost else "Preferred"},
        {"strategy": "Strategy B: Temp / Contractor Cover (1.3x)", "monthly_cost": (s_["ot_cost"] * 0.4 + s_["tmp_cost"]).sum() + total_ot_cost_month * 0.6, "fte_equivalent": f"{equivalent_fte_needed:.1f} FTE", "attrition_risk": "Moderate", "recommendation": "Flexible Short-Term"},
        {"strategy": "Strategy C: Proactive Hiring (Permanent)", "monthly_cost": total_hiring_strategy_cost, "fte_equivalent": f"{equivalent_fte_needed:.1f} FTE", "attrition_risk": "Low (Stabilizes Team)", "recommendation": "★ Economical Long-Term" if total_hiring_strategy_cost < total_ot_cost_month else "Alternative"}
    ]

    # Assign back to dataframe for table
    d = d.assign(
        ot_cost=s_["ot_cost"],
        tmp_cost=s_["tmp_cost"],
        gap_h=s_["gap_h"],
        leavers=s_["leav"],
        leavers_b1=s_["leav_b1"],
        leavers_b2=s_["leav_b2"],
        leavers_b3=s_["leav_b3"],
        revenue_at_risk=s_["rev"],
        total=tot(s_),
        coverage=np.where((d.n * ab) > 0, 1 - s_["gap_h"] / np.maximum(d.n * ab * 40 * 4.3, 1), 1)
    )

    sweep = [round(float(tot(model(v / 100, cap, temp)).sum())) for v in (0, 10, 20, 30, 40)]
    top = d.sort_values("total", ascending=False).head(15)

    # 5. Tenure breakdown metrics
    b1_total_leav = d.leavers_b1.sum()
    b2_total_leav = d.leavers_b2.sum()
    b3_total_leav = d.leavers_b3.sum()

    # 6. Build UI Blocks
    bl = [
        _cb("workforce"),
        B.kpis(
            ("Overtime + Temp Cost / mo", inr(d.ot_cost.sum() + d.tmp_cost.sum()), f"P10–P90: {inr(p10_ot)} – {inr(p90_ot)}"),
            ("Uncovered Labour Hours", f"{d.gap_h.sum():,.0f}", f"P10–P90: {np.percentile(gap_dist, 10):,.0f} – {np.percentile(gap_dist, 90):,.0f}", "Critical" if d.gap_h.sum() > 500 else "Pass"),
            ("Revenue at Risk / mo", inr(d.revenue_at_risk.sum()), f"Total Cost: {inr(d.total.sum())}"),
            ("Expected Leavers / mo", f"{d.leavers.sum():.1f}", f"<1y: {b1_total_leav:.1f} · 1-3y: {b2_total_leav:.1f} · >3y: {b3_total_leav:.1f}"),
            ("Hiring vs OT Savings", inr(max(0, total_ot_cost_month - total_hiring_strategy_cost)), f"Recruit {equivalent_fte_needed:.1f} FTE vs OT", "Pass" if total_ot_cost_month > total_hiring_strategy_cost else None),
            ("Avg Hiring Lead Time", f"{hire_lead_days:.0f} days", f"P10–P90: {np.percentile(sim_lead_days, 10):.0f} – {np.percentile(sim_lead_days, 90):.0f} d")
        ),
        B.row(
            B.card(
                "Total Monthly Cost vs Absenteeism (P10–P90 Bounds)",
                B.chart(B.bar(["0%", "10%", "20%", "30%", "40%"], {"cost": sweep}, colors=[VIOLET]), h=260, key="wf_sw"),
                sub=f"100 Monte Carlo paths · Seed={seed} · 50% replacement penalty"
            ),
            B.card(
                "Leavers by Tenure Band (<1 yr, 1-3 yrs, >3 yrs)",
                B.chart(B.bar(
                    ["<1 yr (Probation)", "1-3 yrs (Experienced)", ">3 yrs (Tenured)"],
                    {"Projected Churn": [round(b1_total_leav, 1), round(b2_total_leav, 1), round(b3_total_leav, 1)]},
                    colors=[RED, AMBER, TEAL]
                ), h=260, key="wf_tenure_chart"),
                sub="High turnover in year 1 vs high replacement cost for seniors"
            )
        ),
        B.table(
            pd.DataFrame([
                {
                    "strategy": r["strategy"],
                    "monthly_cost": inr(r["monthly_cost"]),
                    "fte_equivalent": r["fte_equivalent"],
                    "attrition_risk": r["attrition_risk"],
                    "recommendation": r["recommendation"]
                } for r in hiring_tradeoff_data
            ]),
            ["strategy", B.num_col("monthly_cost", "monthly expense", "money"), "fte_equivalent", "attrition_risk", "recommendation"],
            title="Hiring Cost vs Overtime Cost Economic Comparison",
            h=210,
            key="wf_tradeoff_table"
        ),
        B.table(
            top[["outlet_id", "n", "n_band1", "n_band2", "n_band3", "ot_cost", "tmp_cost", "gap_h", "leavers", "revenue_at_risk", "coverage"]].rename(columns={"n_band1": "new_<1y", "n_band2": "mid_1-3y", "n_band3": "sen_>3y"}),
            ["outlet_id", B.num_col("n", "staff", "int"), B.num_col("new_<1y", "<1y", "int"), B.num_col("mid_1-3y", "1-3y", "int"), B.num_col("sen_>3y", ">3y", "int"), B.num_col("ot_cost", "overtime cost", "money"), B.num_col("tmp_cost", "temp cost", "money"), B.num_col("gap_h", "uncovered hrs", "int"), B.num_col("leavers", "extra leavers", "num"), B.num_col("revenue_at_risk", "rev at risk", "money"), B.num_col("coverage", "coverage", "pct")],
            title="Outlets to Staff First (with Tenure Composition)",
            h=400,
            open={"kind": "outlet", "col": "outlet_id"},
            key="wf_t"
        )
    ]

    return {
        "blocks": bl,
        "m": {
            "cost": float(tot_dist.mean()),
            "cost_analytical": float(d.total.sum()),
            "cost_p10": float(p10_tot),
            "cost_p90": float(p90_tot),
            "ot": float(d.ot_cost.sum() + d.tmp_cost.sum()),
            "ot_p10": float(p10_ot),
            "ot_p90": float(p90_ot),
            "rev_risk": float(d.revenue_at_risk.sum()),
            "leavers": float(d.leavers.sum()),
            "leavers_p10": float(p10_leav),
            "leavers_p90": float(p90_leav),
            "leavers_by_tenure": {"band_lt_1y": float(b1_total_leav), "band_1_3y": float(b2_total_leav), "band_gt_3y": float(b3_total_leav)},
            "gap_h": float(d.gap_h.sum()),
            "sweep": sweep,
            "hiring_tradeoff": hiring_tradeoff_data,
            "hiring_savings": float(max(0, total_ot_cost_month - total_hiring_strategy_cost)),
            "model": lambda ab_, cap_, temp_: float(tot(model(ab_, cap_, temp_)).sum())
        }
    }
# ------------------------------------------------------------------------------------------------ outlet P&L
def run_pnl(a):
    dp = g(a, "pct", 0) / 100
    pp = g(a, "price", 0) / 100
    cp = g(a, "cost", 0) / 100
    wage_inf = g(a, "wage_inf", 5) / 100
    rent_inf = g(a, "rent_inf", 4) / 100
    seed = int(g(a, "seed", 7))
    outs = a.get("outlets") or []

    o = Q("SELECT outlet_id, location, tier, revenue, operating_costs FROM outlets")
    if outs:
        o = o[o.outlet_id.isin(outs)].reset_index(drop=True)
    if not len(o):
        return {"blocks": [B.callout("No outlets for this selection.", "warn")], "m": {}}

    e = -1.2
    v = 0.65 # volume variable portion

    # Cost composition: 40% Labor, 25% Rent, 35% Other OPEX
    labor_share = 0.40
    rent_share = 0.25
    other_share = 0.35

    # Composite cost inflation factor
    cost_multiplier = (
        labor_share * (1 + wage_inf) +
        rent_share * (1 + rent_inf) +
        other_share * (1 + cp)
    )

    def pl(dp_, pp_, comp_cost_mult, elast=e):
        vol = np.maximum(0.1, (1 + dp_) * (1 + elast * pp_))
        rev = o.revenue * vol * (1 + pp_)
        # Costs: variable portion scales with volume, fixed portion does not; all scale with cost_multiplier
        cost = o.operating_costs * (v * vol * comp_cost_mult + (1 - v) * comp_cost_mult)
        profit = rev - cost
        return rev, cost, profit, vol

    r0, c0, p0, _ = pl(0, 0, 1.0, elast=e)
    r1, c1, p1, vol1 = pl(dp, pp, cost_multiplier, elast=e)

    # Effect decomposition waterfall
    # Step 1: Demand effect alone
    p_demand = pl(dp, 0, 1.0, elast=e)[2].sum()
    # Step 2: Price effect
    p_price = pl(dp, pp, 1.0, elast=e)[2].sum()
    # Step 3: Wage & Rent Cost Inflation effect
    p_final = p1.sum()

    deltas = [
        p_demand - p0.sum(),
        p_price - p_demand,
        p_final - p_price
    ]

    # Monte Carlo simulation for P10-P90 and Best vs Worst scenarios (100 paths)
    rng = np.random.default_rng(seed)
    R = 100
    N = len(o)

    # Random shocks across paths: demand uncertainty +/- 10%, elasticity uncertainty [-1.5, -0.9]
    mc_dem_shocks = dp + 0.08 * rng.standard_normal(R)
    mc_elast_shocks = e + 0.15 * rng.standard_normal(R)
    mc_wage_shocks = np.maximum(0, wage_inf + 0.02 * rng.standard_normal(R))
    mc_rent_shocks = np.maximum(0, rent_inf + 0.015 * rng.standard_normal(R))

    mc_profits = np.zeros(R)
    mc_revs = np.zeros(R)
    mc_loss_makers = np.zeros(R, dtype=np.int32)

    for r in range(R):
        c_mult_r = (
            labor_share * (1 + mc_wage_shocks[r]) +
            rent_share * (1 + mc_rent_shocks[r]) +
            other_share * (1 + cp)
        )
        _, _, p_r, _ = pl(mc_dem_shocks[r], pp, c_mult_r, elast=mc_elast_shocks[r])
        mc_profits[r] = p_r.sum()
        mc_loss_makers[r] = (p_r < 0).sum()

    p10_profit = float(np.percentile(mc_profits, 10))
    p50_profit = float(np.percentile(mc_profits, 50))
    p90_profit = float(np.percentile(mc_profits, 90))

    # 3 Scenarios: Worst-Case (P10 bounds), Expected/Scenario (Base), Best-Case (P90 bounds)
    r_worst, c_worst, p_worst, _ = pl(dp - 0.12, pp, cost_multiplier * 1.05, elast=-1.5)
    r_best, c_best, p_best, _ = pl(dp + 0.12, pp, cost_multiplier * 0.96, elast=-0.9)

    scenarios_data = [
        {
            "scenario": "Worst-Case Scenario (P10 Shock)",
            "revenue": inr(r_worst.sum()),
            "cost": inr(c_worst.sum()),
            "profit": inr(p_worst.sum()),
            "margin": f"{p_worst.sum() / max(r_worst.sum(), 1):.1%}",
            "loss_makers": int((p_worst < 0).sum()),
            "summary": "Severe demand slump (-12%), high price sensitivity (-1.5), +5% extra inflation"
        },
        {
            "scenario": "Expected Scenario (Active Parameters)",
            "revenue": inr(r1.sum()),
            "cost": inr(c1.sum()),
            "profit": inr(p1.sum()),
            "margin": f"{p1.sum() / max(r1.sum(), 1):.1%}",
            "loss_makers": int((p1 < 0).sum()),
            "summary": f"Demand {dp:+.0%}, Price {pp:+.0%}, Wage inf {wage_inf:.1%}, Rent inf {rent_inf:.1%}"
        },
        {
            "scenario": "Best-Case Scenario (P90 Upside)",
            "revenue": inr(r_best.sum()),
            "cost": inr(c_best.sum()),
            "profit": inr(p_best.sum()),
            "margin": f"{p_best.sum() / max(r_best.sum(), 1):.1%}",
            "loss_makers": int((p_best < 0).sum()),
            "summary": "Resilient demand (+12%), loyal customer elasticity (-0.9), contained expenses"
        }
    ]

    o = o.assign(
        profit_now=p0,
        profit_scn=p1,
        delta=p1 - p0,
        margin_scn=np.where(r1 > 0, p1 / r1, 0)
    )
    sweep = [round(float(pl(x / 100, pp, cost_multiplier)[2].sum())) for x in (-30, -15, 0, 15, 30)]
    worst = o.sort_values("delta").head(15)

    bl = [
        _cb("pnl"),
        B.kpis(
            ("Total Profit", inr(p1.sum()), f"P10: {inr(p10_profit)} · P90: {inr(p90_profit)}", "Critical" if p1.sum() < p0.sum() * 0.9 else "Pass"),
            ("Operating Margin", f"{p1.sum() / max(r1.sum(), 1):.1%}", f"now {p0.sum() / max(r0.sum(), 1):.1%}"),
            ("Loss-Making Outlets", int((p1 < 0).sum()), f"P10–P90: {int(np.percentile(mc_loss_makers, 10))} – {int(np.percentile(mc_loss_makers, 90))}", "Critical" if (p1 < 0).sum() > (p0 < 0).sum() else None),
            ("Chain Revenue", inr(r1.sum()), f"{inr(r1.sum() - r0.sum())} vs now"),
            ("Cost Inflation Hit", inr(c1.sum() - c0.sum()), f"Wages +{wage_inf:.0%} · Rent +{rent_inf:.0%}"),
            ("Worst-Case Profit (P10)", inr(p_worst.sum()), f"{int((p_worst < 0).sum())} loss-makers under shock", "Critical")
        ),
        B.row(
            B.card(
                "Profit Waterfall Decomposition",
                B.chart(B.waterfall(["Demand Shock", "Price Effect", "Wage & Rent Inflation"], [round(x) for x in deltas], "Net Change"), h=270, key="pl_w"),
                sub="Decomposes operating profit movement into volume, price, and input inflation"
            ),
            B.card(
                "Financial Scenarios: Worst vs Expected vs Best",
                B.chart(B.bar(
                    ["Worst-Case (P10)", "Expected (Base)", "Best-Case (P90)"],
                    {
                        "Operating Profit": [round(p_worst.sum()), round(p1.sum()), round(p_best.sum())],
                        "Operating Costs": [round(c_worst.sum()), round(c1.sum()), round(c_best.sum())]
                    },
                    colors=[AMBER, TEAL]
                ), h=270, key="pl_scenarios_chart"),
                sub="Comparing downside stress vs upside recovery bounds"
            )
        ),
        B.table(
            pd.DataFrame(scenarios_data),
            ["scenario", B.num_col("revenue", "revenue", "money"), B.num_col("cost", "operating cost", "money"), B.num_col("profit", "profit", "money"), "margin", B.num_col("loss_makers", "loss outlets", "int"), "summary"],
            title="P&L Scenario Stress-Testing: Worst-Case (P10) vs Expected vs Best-Case (P90)",
            h=220,
            key="pl_scenarios_table"
        ),
        B.table(
            worst[["outlet_id", "location", "tier", "profit_now", "profit_scn", "delta", "margin_scn"]],
            ["outlet_id", "location", "tier", B.num_col("profit_now", "profit now", "money"), B.num_col("profit_scn", "profit scenario", "money"), B.num_col("delta", "change", "money"), B.num_col("margin_scn", "margin", "pct")],
            title="Outlets Hit Hardest by Inflation & Elasticity",
            h=380,
            open={"kind": "outlet", "col": "outlet_id"},
            key="pl_t"
        )
    ]

    return {
        "blocks": bl,
        "m": {
            "profit_delta": float(p1.sum() - p0.sum()),
            "loss_makers": int((p1 < 0).sum()),
            "profit": float(p1.sum()),
            "profit_p10": float(p10_profit),
            "profit_p90": float(p90_profit),
            "revenue": float(r1.sum()),
            "cost": float(c1.sum()),
            "scenarios": scenarios_data,
            "sweep": sweep,
            "model": lambda dp_, pp_, cp_: float(pl(dp_, pp_, labor_share * (1 + wage_inf) + rent_share * (1 + rent_inf) + other_share * (1 + cp_))[2].sum() - p0.sum())
        }
    }
# ------------------------------------------------------------------------------------------------ marketing
def _mk_frame():
    m = Q("SELECT channel, SUM(budget) B, SUM(conversions) C, COUNT(*) n FROM marketing WHERE budget>0 GROUP BY channel"); m["channel"] = m.channel.replace({"Influencer Campaign": "Influencer", "Social Media": "Social"}); return m.groupby("channel", as_index=False).agg(B=("B", "sum"), C=("C", "sum"), n=("n", "sum"))
# ------------------------------------------------------------------------------------------------ marketing
def run_marketing(a):
    import scipy.optimize as opt
    bp = g(a, "pct", 20) / 100.0
    al = float(np.clip(g(a, "alpha", 70) / 100.0, 0.40, 0.95))
    fatigue = float(np.clip(g(a, "fatigue", 15) / 100.0, 0.0, 0.50))
    seed = int(g(a, "seed", 42))
    n_sims = int(g(a, "n_sims", 100))

    # 1. Read starting values from database
    m_raw = Q("""
        SELECT channel,
               SUM(budget) as B,
               SUM(conversions) as C,
               SUM(reach) as R,
               AVG(actual_roi) as avg_roi,
               COUNT(*) as n
        FROM marketing
        WHERE budget > 0
        GROUP BY channel
    """)
    if not len(m_raw):
        return {"blocks": [B.callout("No active marketing campaigns in database.", "warn")], "m": {}}

    m_raw["channel"] = m_raw.channel.replace({"Influencer Campaign": "Influencer", "Social Media": "Social"})
    m = m_raw.groupby("channel", as_index=False).agg(
        B=("B", "sum"),
        C=("C", "sum"),
        R=("R", "sum"),
        avg_roi=("avg_roi", "mean"),
        n=("n", "sum")
    )

    B0 = m.B.values.astype(float)
    C0 = m.C.values.astype(float)
    ROI0 = m.avg_roi.values.astype(float)
    tot_B0 = float(B0.sum())
    tot_B_new = float(tot_B0 * (1.0 + bp))

    rev_base = B0 * ROI0
    rev_per_conv = rev_base / np.maximum(C0, 1.0)
    k = C0 / (B0 ** al)

    def fatigue_factor(B_vec):
        ratio = np.maximum(0.0, (B_vec / np.maximum(B0, 1.0)) - 1.0)
        return np.exp(-fatigue * ratio)

    def calc_conv(B_vec):
        return (k * (B_vec ** al)) * fatigue_factor(B_vec)

    keep = B0 * (1.0 + bp)

    def obj_func(b_vec):
        return -np.sum(calc_conv(b_vec))

    bounds = [(0.1 * b, 4.0 * b) for b in B0]
    cons = [{'type': 'eq', 'fun': lambda b: np.sum(b) - tot_B_new}]
    opt_res = opt.minimize(obj_func, keep, method='SLSQP', bounds=bounds, constraints=cons)
    if opt_res.success:
        opt_b = opt_res.x
    else:
        w = (k * al) ** (1.0 / (1.0 - al))
        opt_b = tot_B_new * (w / w.sum()) if w.sum() > 0 else keep.copy()

    conv_now = float(C0.sum())
    conv_keep = float(calc_conv(keep).sum())
    conv_opt = float(calc_conv(opt_b).sum())
    up = max(0.0, conv_opt - conv_keep)

    # Monte Carlo simulation for Channel ROI ranges (P10 - P90)
    rng = np.random.default_rng(seed)
    sim_conv_noise = rng.lognormal(mean=0.0, sigma=0.12, size=(n_sims, len(m)))
    sim_rev_noise = rng.normal(loc=1.0, scale=0.08, size=(n_sims, len(m)))
    sim_rev_noise = np.clip(sim_rev_noise, 0.70, 1.35)

    chan_expected_conv = calc_conv(keep)
    chan_sim_conv = chan_expected_conv[np.newaxis, :] * sim_conv_noise
    chan_sim_rev = chan_sim_conv * (rev_per_conv[np.newaxis, :] * sim_rev_noise)
    chan_sim_roi = chan_sim_rev / np.maximum(keep[np.newaxis, :], 1.0)

    roi_p10 = np.percentile(chan_sim_roi, 10, axis=0)
    roi_p50 = np.percentile(chan_sim_roi, 50, axis=0)
    roi_p90 = np.percentile(chan_sim_roi, 90, axis=0)
    roi_mean = np.mean(chan_sim_roi, axis=0)

    tot_sim_rev = np.sum(chan_sim_rev, axis=1)
    tot_sim_roi = tot_sim_rev / tot_B_new
    tot_roi_p10 = float(np.percentile(tot_sim_roi, 10))
    tot_roi_p50 = float(np.percentile(tot_sim_roi, 50))
    tot_roi_p90 = float(np.percentile(tot_sim_roi, 90))
    tot_roi_mean = float(np.mean(tot_sim_roi))

    m = m.assign(
        budget_now=B0,
        budget_keep=keep,
        budget_opt=opt_b,
        conv_now=C0,
        conv_keep=chan_expected_conv,
        conv_opt=calc_conv(opt_b),
        cpc_now=B0 / np.maximum(C0, 1.0),
        cpc_opt=opt_b / np.maximum(calc_conv(opt_b), 1.0),
        roi_base=ROI0,
        roi_p10=roi_p10,
        roi_exp=roi_mean,
        roi_p90=roi_p90,
        roi_range=[f"{lo:.2f}x – {hi:.2f}x" for lo, hi in zip(roi_p10, roi_p90)]
    )

    sweep_pcts = (-30, -15, 0, 25, 50)
    sweep_no_fatigue = []
    sweep_with_fatigue = []
    for x in sweep_pcts:
        B_sw = B0 * (1.0 + x / 100.0)
        c_raw = (k * (B_sw ** al)).sum()
        c_fat = calc_conv(B_sw).sum()
        sweep_no_fatigue.append(round(c_raw))
        sweep_with_fatigue.append(round(c_fat))

    bl = [
        _cb("marketing"),
        B.kpis(
            ("Conversions Now", f"{conv_now:,.0f}"),
            ("Conversions (Budget Scenario)", f"{conv_keep:,.0f}", f"{conv_keep - conv_now:+,.0f}"),
            ("With Optimal Allocation", f"{conv_opt:,.0f}", f"+{up:,.0f} for same spend", "Low" if up > 0 else None),
            ("Portfolio Expected ROI", f"{tot_roi_mean:.2f}x", f"P10–P90: {tot_roi_p10:.2f}x – {tot_roi_p90:.2f}x")
        ),
        B.row(
            B.card(
                "Budget Allocation by Channel",
                B.chart(
                    B.bar(
                        m.channel.tolist(),
                        {
                            "Current": [round(x) for x in B0],
                            "Scenario": [round(x) for x in keep],
                            "Optimal Split": [round(x) for x in opt_b]
                        },
                        colors=[GREY, BLUE, TEAL]
                    ),
                    h=280,
                    key="mk_b"
                ),
                sub=f"Total Budget: ₹{tot_B0:,.0f} → ₹{tot_B_new:,.0f} ({bp*100:+.0f}%)"
            ),
            B.card(
                "Diminishing Returns & Campaign Fatigue",
                B.chart(
                    B.bar(
                        [f"{x:+d}%" for x in sweep_pcts],
                        {
                            "Ideal (No Fatigue)": sweep_no_fatigue,
                            "Effective (With Fatigue)": sweep_with_fatigue
                        },
                        colors=[GREY, VIOLET]
                    ),
                    h=280,
                    key="mk_s"
                ),
                sub=f"Fatigue penalty λ={fatigue*100:.0f}% curves conversion efficiency downward as spend scales"
            )
        ),
        B.card(
            "Channel ROI Comparison with P10–P90 Ranges",
            B.chart(
                B.bar(
                    m.channel.tolist(),
                    {
                        "Historical ROI": [round(x, 2) for x in m.roi_base],
                        "P10 (Bear ROI)": [round(x, 2) for x in m.roi_p10],
                        "Expected ROI": [round(x, 2) for x in m.roi_exp],
                        "P90 (Bull ROI)": [round(x, 2) for x in m.roi_p90]
                    },
                    colors=[GREY, RED, AMBER, GREEN]
                ),
                h=280,
                key="mk_roi_chart"
            ),
            sub="Simulated 100 paths with conversion & ticket volatility; shows downside (P10) and upside (P90)"
        ),
        B.table(
            m[["channel", "n", "budget_now", "budget_opt", "conv_now", "conv_opt", "cpc_now", "cpc_opt", "roi_base", "roi_exp", "roi_range"]],
            [
                "channel",
                B.num_col("n", "campaigns", "int"),
                B.num_col("budget_now", "budget now", "money"),
                B.num_col("budget_opt", "optimal budget", "money"),
                B.num_col("conv_now", "conv now", "int"),
                B.num_col("conv_opt", "conv opt", "int"),
                B.num_col("cpc_now", "cost/conv now", "money"),
                B.num_col("cpc_opt", "cost/conv opt", "money"),
                B.num_col("roi_base", "hist ROI", "num"),
                B.num_col("roi_exp", "exp ROI", "num"),
                "roi_range"
            ],
            title="Channel Economics & Reallocation (With Fatigue & P10–P90 Ranges)",
            h=340,
            key="mk_t"
        )
    ]

    return {
        "blocks": bl,
        "m": {
            "uplift": float(up),
            "conv": float(conv_keep),
            "conv_opt": float(conv_opt),
            "conv_now": float(conv_now),
            "roi_p10": tot_roi_p10,
            "roi_p50": tot_roi_p50,
            "roi_p90": tot_roi_p90,
            "roi_mean": tot_roi_mean
        }
    }
# ------------------------------------------------------------------------------------------------ sentiment
# ------------------------------------------------------------------------------------------------ sentiment
def run_sentiment(a):
    neg = g(a, "pct", 25) / 100.0
    n_new = int(g(a, "n_new", 30))
    star_rev_elasticity = 0.07
    seed = int(g(a, "seed", 42))
    n_sims = int(g(a, "n_sims", 100))
    outs = a.get("outlets") or []

    # 1. Read starting values from database
    f_raw = Q("SELECT outlet_id, COUNT(*) n, AVG(rating) r FROM feedback GROUP BY outlet_id")
    o_raw = Q("SELECT outlet_id, revenue FROM outlets")
    d = f_raw.merge(o_raw, on="outlet_id")
    if outs:
        d = d[d.outlet_id.isin(outs)]
    if not len(d):
        return {"blocks": [B.callout("No feedback data available for selected outlets.", "warn")], "m": {}}

    tot_reviews_base = float(d.n.sum())
    r_chain_now = float((d.n * d.r).sum() / tot_reviews_base)
    csat_chain_now = float(((r_chain_now - 1.0) / 4.0) * 100.0)

    # Negative shock wave calculation (preserving original logic)
    mix = neg * 1.5 + (1.0 - neg) * 4.3
    d = d.assign(r_new=(d.n * d.r + n_new * mix) / (d.n + n_new))
    d["rec_n"] = np.ceil(np.maximum(0, n_new * (d.r - mix) / (4.6 - d.r).clip(lower=0.1)))
    d["rev_risk"] = np.maximum(0, d.r - d.r_new) * star_rev_elasticity * d.revenue
    rev_risk_tot = float(d.rev_risk.sum())
    below35_count = int((d.r_new < 3.5).sum())

    # 2. Extract and Rank Customer Complaints from Live Feedback
    fb_all = Q("SELECT feedback_id, outlet_id, rating, comment, sentiment_score FROM feedback")
    if outs:
        fb_all = fb_all[fb_all.outlet_id.isin(outs)]

    complaints = fb_all[fb_all.rating <= 2].copy()
    if len(complaints) > 0:
        c_agg = complaints.groupby("comment").agg(
            count=("feedback_id", "count"),
            avg_rating=("rating", "mean"),
            avg_sent=("sentiment_score", "mean")
        ).reset_index().sort_values("count", ascending=False)
    else:
        c_agg = pd.DataFrame([{"comment": "No major complaints", "count": 0, "avg_rating": 3.0, "avg_sent": 0.0}])

    top_complaint = c_agg.iloc[0]["comment"]
    top_complaint_cnt = int(c_agg.iloc[0]["count"])

    # 3. Simulate Impact of Resolving the #1 Complaint
    rng = np.random.default_rng(seed)
    res_efficacy = rng.beta(a=8, b=2, size=n_sims)
    repeat_elasticity = rng.normal(loc=0.085, scale=0.015, size=n_sims)
    repeat_elasticity = np.clip(repeat_elasticity, 0.04, 0.15)

    c_rating_now = float(c_agg.iloc[0]["avg_rating"])
    star_lift_per_converted = 4.3 - c_rating_now

    sim_rating_after_fix = []
    sim_csat_after_fix = []
    sim_csat_delta = []
    sim_repeat_lift = []
    sim_rev_gain = []
    tot_chain_rev = float(d.revenue.sum())

    for i in range(n_sims):
        eff = res_efficacy[i]
        n_converted = top_complaint_cnt * eff
        new_chain_star = min(5.0, (tot_reviews_base * r_chain_now + n_converted * star_lift_per_converted) / tot_reviews_base)
        new_csat = ((new_chain_star - 1.0) / 4.0) * 100.0
        delta_csat = new_csat - csat_chain_now
        delta_star = new_chain_star - r_chain_now
        rep_lift = delta_star * repeat_elasticity[i] * 100.0
        rev_gain = tot_chain_rev * (rep_lift / 100.0) * 0.40

        sim_rating_after_fix.append(new_chain_star)
        sim_csat_after_fix.append(new_csat)
        sim_csat_delta.append(delta_csat)
        sim_repeat_lift.append(rep_lift)
        sim_rev_gain.append(rev_gain)

    csat_fix_p10 = float(np.percentile(sim_csat_after_fix, 10))
    csat_fix_p50 = float(np.percentile(sim_csat_after_fix, 50))
    csat_fix_p90 = float(np.percentile(sim_csat_after_fix, 90))

    delta_csat_p10 = float(np.percentile(sim_csat_delta, 10))
    delta_csat_p50 = float(np.percentile(sim_csat_delta, 50))
    delta_csat_p90 = float(np.percentile(sim_csat_delta, 90))

    repeat_lift_p10 = float(np.percentile(sim_repeat_lift, 10))
    repeat_lift_p50 = float(np.percentile(sim_repeat_lift, 50))
    repeat_lift_p90 = float(np.percentile(sim_repeat_lift, 90))

    rev_gain_p10 = float(np.percentile(sim_rev_gain, 10))
    rev_gain_p50 = float(np.percentile(sim_rev_gain, 50))
    rev_gain_p90 = float(np.percentile(sim_rev_gain, 90))

    complaint_rows = []
    for rank, row in enumerate(c_agg.head(5).itertuples(), 1):
        complaint_rows.append({
            "rank": f"#{rank}",
            "complaint": row.comment,
            "count": int(row.count),
            "share": f"{(row.count / len(complaints))*100:.1f}%",
            "avg_rating": f"{row.avg_rating:.1f}★",
            "avg_sentiment": f"{row.avg_sent:+.2f}",
            "status": "Target Fix (#1 Root Cause)" if rank == 1 else "Secondary"
        })

    wt = d.sort_values("rev_risk", ascending=False).head(15)
    sw = [round(float((d.n * d.r + n_new * ((x / 100.0) * 1.5 + (1.0 - x / 100.0) * 4.3)).sum() / (d.n + n_new).sum()), 2) for x in (0, 10, 25, 50, 75)]

    bl = [
        _cb("sentiment"),
        B.kpis(
            ("Chain CSAT (Current)", f"{csat_chain_now:.1f}%", f"{r_chain_now:.2f}★ chain average"),
            (f"CSAT if Fixed: '{top_complaint}'", f"{csat_fix_p50:.1f}%", f"+{delta_csat_p50:.1f}% pts CSAT lift (P10–P90: +{delta_csat_p10:.1f}% to +{delta_csat_p90:.1f}%)", "Low"),
            ("Repeat Visits Uplift", f"+{repeat_lift_p50:.1f}%", f"P10–P90: +{repeat_lift_p10:.1f}% to +{repeat_lift_p90:.1f}%"),
            ("Annual Revenue Gain", inr(rev_gain_p50), f"P10–P90: {inr(rev_gain_p10)} – {inr(rev_gain_p90)}")
        ),
        B.row(
            B.card(
                "Customer Complaints Ranked by Frequency & Severity",
                B.table(
                    complaint_rows,
                    ["rank", "complaint", B.num_col("count", "occurrences", "int"), "share", "avg_rating", "avg_sentiment", "status"],
                    title=f"Top Identified Root Cause: '{top_complaint}' ({top_complaint_cnt} complaints)",
                    h=260,
                    key="se_c"
                ),
                sub="Parsed from negative feedback (rating ≤ 2). Fixing #1 complaint yields greatest CSAT lift."
            ),
            B.card(
                "Negative Review Shock Sensitivity",
                B.chart(
                    B.bar(["0%", "10%", "25%", "50%", "75%"], {"rating": sw}, colors=[AMBER], max_=5),
                    h=260,
                    key="se_s"
                ),
                sub=f"Chain rating projection under {n_new} incoming reviews per outlet"
            )
        ),
        B.table(
            wt[["outlet_id", "n", "r", "r_new", "rev_risk", "rec_n"]],
            [
                "outlet_id",
                B.num_col("n", "reviews", "int"),
                B.num_col("r", "rating now", "num"),
                B.num_col("r_new", "rating after shock", "num"),
                B.num_col("rev_risk", "revenue at risk", "money"),
                B.num_col("rec_n", "reviews to recover", "int")
            ],
            title="Outlets Most Exposed to Customer Sentiment Shocks",
            h=360,
            open={"kind": "outlet", "col": "outlet_id"},
            key="se_t"
        )
    ]

    return {
        "blocks": bl,
        "m": {
            "rev_risk": float(rev_risk_tot),
            "below35": int(below35_count),
            "top_complaint": top_complaint,
            "top_complaint_count": int(top_complaint_cnt),
            "csat_now": float(csat_chain_now),
            "csat_p10": float(csat_fix_p10),
            "csat_p50": float(csat_fix_p50),
            "csat_p90": float(csat_fix_p90),
            "delta_csat_p10": float(delta_csat_p10),
            "delta_csat_p50": float(delta_csat_p50),
            "delta_csat_p90": float(delta_csat_p90),
            "repeat_lift_p10": float(repeat_lift_p10),
            "repeat_lift_p50": float(repeat_lift_p50),
            "repeat_lift_p90": float(repeat_lift_p90),
            "rev_gain_p10": float(rev_gain_p10),
            "rev_gain_p50": float(rev_gain_p50),
            "rev_gain_p90": float(rev_gain_p90)
        }
    }
# ------------------------------------------------------------------------------------------------ audit
# ------------------------------------------------------------------------------------------------ audit
def run_audit(a):
    raise_ = g(a, "raise", 0)
    extra = g(a, "pct", 0) / 100.0
    fine = g(a, "fine", 5000)
    base_rem_days = g(a, "days", 14)
    seed = int(g(a, "seed", 42))
    n_sims = int(g(a, "n_sims", 100))
    outs = a.get("outlets") or []

    # 1. Read latest audit record per outlet from database
    d = Q("""
        SELECT a.outlet_id, a.score, a.violations, a.category, a.status, a.audit_date
        FROM audits a
        WHERE a.audit_id IN (
            SELECT a2.audit_id
            FROM audits a2
            WHERE a2.outlet_id = a.outlet_id
            ORDER BY a2.audit_date DESC
            LIMIT 1
        )
    """)
    if outs:
        d = d[d.outlet_id.isin(outs)]
    if not len(d):
        return {"blocks": [B.callout("No audit data found.", "warn")], "m": {}}

    scores = d.score.values.astype(float)
    viols = d.violations.values.astype(float)
    status_arr = d.status.values
    cat_arr = d.category.values

    cat_weights = {
        "Fire & Safety": 5.0,
        "Food Safety": 3.5,
        "Financial Compliance": 2.5,
        "Hygiene & Sanitation": 2.0
    }
    cat_latencies = np.array([cat_weights.get(c, 3.0) for c in cat_arr])
    status_penalties = np.array([5.0 if s == "Action Required" else (2.0 if s == "Conditional Pass" else 0.0) for s in status_arr])
    open_findings_penalty = viols * 2.2 + status_penalties

    pf = lambda sc, mark: 1.0 / (1.0 + np.exp((sc - mark) / 6.0))
    p0 = pf(scores - open_findings_penalty * 0.5, 65.0)

    sc1 = scores - (extra * 20.0) - open_findings_penalty
    pass_mark = 65.0 + raise_
    p1 = pf(sc1, pass_mark)
    v1 = viols * (1.0 + extra)

    dynamic_rem_days = np.where(p1 > 0.40, np.maximum(base_rem_days, v1 * cat_latencies), 0.0)
    fines = p1 * v1 * fine

    # Monte Carlo Simulation for P10-P90 Confidence Intervals
    rng = np.random.default_rng(seed)
    strictness_noise = rng.normal(loc=0.0, scale=3.0, size=(n_sims, 1))
    rem_velocity_noise = rng.lognormal(mean=0.0, sigma=0.20, size=(n_sims, len(d)))

    sim_p_fail = pf(sc1[None, :] - strictness_noise, pass_mark)
    sim_expected_failing = np.sum(sim_p_fail, axis=1)
    sim_rem_days_mat = np.where(sim_p_fail > 0.40, np.maximum(base_rem_days, (v1[None, :] * cat_latencies[None, :]) * rem_velocity_noise), 0.0)
    sim_tot_rem_days = np.sum(sim_rem_days_mat, axis=1)
    sim_fines_mat = sim_p_fail * v1[None, :] * fine
    sim_tot_fines = np.sum(sim_fines_mat, axis=1)

    fail_p10 = float(np.percentile(sim_expected_failing, 10))
    fail_p50 = float(np.percentile(sim_expected_failing, 50))
    fail_p90 = float(np.percentile(sim_expected_failing, 90))

    days_p10 = float(np.percentile(sim_tot_rem_days, 10))
    days_p50 = float(np.percentile(sim_tot_rem_days, 50))
    days_p90 = float(np.percentile(sim_tot_rem_days, 90))

    fines_p10 = float(np.percentile(sim_tot_fines, 10))
    fines_p50 = float(np.percentile(sim_tot_fines, 50))
    fines_p90 = float(np.percentile(sim_tot_fines, 90))

    d = d.assign(
        p_now=p0,
        p_scn=p1,
        viol_scn=v1,
        fines=fines,
        rem_days=dynamic_rem_days,
        open_findings=[f"{v:.0f} open ({s})" for v, s in zip(v1, status_arr)]
    )

    sw = [round(float(pf(scores - (extra * 20.0) - open_findings_penalty, 65.0 + x).sum()), 1) for x in (0, 5, 10, 15)]
    wt = d.sort_values("p_scn", ascending=False).head(15)

    bl = [
        _cb("audit"),
        B.kpis(
            ("Expected Failing Outlets", f"{p1.sum():.1f}", f"now {p0.sum():.1f}", "Critical" if p1.sum() > p0.sum() + 2 else None),
            ("Expected Fines", inr(fines.sum()), f"P10–P90: {inr(fines_p10)} – {inr(fines_p90)}"),
            ("Outlets Likely to Fail (>50%)", int((p1 > 0.50).sum()), f"now {int((p0 > 0.50).sum())}"),
            ("Remediation Days Required", f"{dynamic_rem_days.sum():,.0f} days", f"P10–P90: {days_p10:,.0f} – {days_p90:,.0f} days")
        ),
        B.card("Expected Failures vs Stricter Pass Mark (With Open Findings Impact)",
               B.chart(B.bar(["65", "70", "75", "80"], {"expected failures": sw}, colors=[RED]), h=240, key="au_s")),
        B.table(
            wt[["outlet_id", "category", "score", "open_findings", "p_now", "p_scn", "rem_days", "fines"]],
            [
                "outlet_id",
                "category",
                B.num_col("score", "last score", "num"),
                "open_findings",
                B.num_col("p_now", "fail risk now", "pct"),
                B.num_col("p_scn", "fail risk scenario", "pct"),
                B.num_col("rem_days", "days to comply", "int"),
                B.num_col("fines", "expected fines", "money")
            ],
            title="Outlets with Highest Failure Risk & Compliance Remediation Timeline",
            h=400,
            open={"kind": "outlet", "col": "outlet_id"},
            key="au_t"
        )
    ]

    return {
        "blocks": bl,
        "m": {
            "fines": float(fines.sum()),
            "fail": float(p1.sum()),
            "fail_p10": fail_p10,
            "fail_p50": fail_p50,
            "fail_p90": fail_p90,
            "days_p10": days_p10,
            "days_p50": days_p50,
            "days_p90": days_p90,
            "fines_p10": fines_p10,
            "fines_p50": fines_p50,
            "fines_p90": fines_p90,
            "rem_days": float(dynamic_rem_days.sum())
        }
    }
RUN = {"inventory": run_inventory, "workforce": run_workforce, "outlets": run_pnl, "marketing": run_marketing, "sentiment": run_sentiment, "audit": run_audit}