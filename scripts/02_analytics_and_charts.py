import json
import os
from pathlib import Path
from urllib.parse import quote_plus

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from dotenv import find_dotenv, load_dotenv
from scipy import stats
from sqlalchemy import create_engine, text


# Visual palette: clean consulting theme
PALETTE = {
    "bg": "#FFFFFF",
    "panel": "#F8FAFC",
    "grid": "#E2E8F0",
    "text": "#0F172A",
    "muted": "#475569",
    "ozempic": "#0284C7",      # Novo Nordisk / Ozempic blue
    "mounjaro": "#EA580C",     # Eli Lilly / Mounjaro orange
    "star": "#059669",         # Emerald green
    "attack": "#DC2626",       # High-priority attack red
    "defend": "#2563EB",       # Defend blue
    "monitor": "#64748B",      # Monitor slate
    "accent": "#7C3AED",       # Highlight purple
}

CHARTS_DIR = Path("outputs/charts")
EXPORTS_DIR = Path("powerbi/data_exports")
METRICS_PATH = Path("outputs/verified_metrics.json")


def get_engine():
    """Create SQLAlchemy MySQL engine from .env credentials."""
    load_dotenv(find_dotenv(usecwd=True))
    user = os.getenv("MYSQL_USER")
    password = os.getenv("MYSQL_PASS")
    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    db_name = os.getenv("DB_NAME", "pharma_glp1")

    if not user or not password:
        raise ValueError("Missing MYSQL_USER or MYSQL_PASS in .env")

    url = f"mysql+pymysql://{user}:{quote_plus(password)}@{host}:{port}/{db_name}"
    return create_engine(url)


def configure_matplotlib() -> None:
    """Apply clean, consistent consulting-grade matplotlib styling."""
    plt.rcParams.update({
        "figure.facecolor": PALETTE["bg"],
        "axes.facecolor": PALETTE["bg"],
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.titlesize": 14,
        "axes.titleweight": "bold",
        "axes.titlecolor": PALETTE["text"],
        "axes.labelsize": 11,
        "axes.labelcolor": PALETTE["text"],
        "xtick.color": PALETTE["muted"],
        "ytick.color": PALETTE["muted"],
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.facecolor": PALETTE["bg"],
    })


def add_source_footer(fig: plt.Figure, note: str = "") -> None:
    """Add standardized CMS source attribution footer to a figure."""
    base = "Source: CMS Medicare Part D Prescribers (CY2023–CY2024) | pharma_glp1 MySQL Star Schema"
    footer = f"{base}  |  {note}" if note else base
    fig.text(0.01, -0.02, footer, fontsize=8.5, color=PALETTE["muted"], ha="left")


def load_views_and_tables(engine) -> dict[str, pd.DataFrame]:
    """Load all 5 production views and 3 star schema tables from MySQL."""
    queries = {
        "exec_yoy": "SELECT * FROM vw_exec_yoy_summary ORDER BY data_year, brand_name",
        "deciles_2024": "SELECT * FROM vw_hcp_deciles_2024 ORDER BY volume_rank",
        "switching": "SELECT * FROM vw_hcp_switching_23_24",
        "territory": "SELECT * FROM vw_territory_state_matrix ORDER BY total_class_trx_2024 DESC",
        "specialty": "SELECT * FROM vw_specialty_performance ORDER BY total_trx_2024 DESC",
        "dim_brand": "SELECT * FROM dim_brand ORDER BY brand_id",
        "dim_hcp": "SELECT * FROM dim_hcp",
        "fact_rx": "SELECT * FROM fact_rx",
    }
    data: dict[str, pd.DataFrame] = {}
    with engine.connect() as conn:
        for name, sql in queries.items():
            df = pd.read_sql(text(sql), conn)
            data[name] = df
            print(f"Loaded `{name}`: {len(df):,} rows")
    return data


def compute_pareto_analysis(df_deciles: pd.DataFrame) -> dict:
    """Compute decile-level summary, top-3 decile Pareto stats, and Gini coefficient."""
    dec_summary = (
        df_deciles.groupby("decile", as_index=False)
        .agg(
            hcp_count=("npi", "count"),
            total_trx=("total_class_trx_2024", "sum"),
            ozempic_trx=("ozempic_trx_2024", "sum"),
            mounjaro_trx=("mounjaro_trx_2024", "sum"),
            total_cost=("total_drug_cost_2024", "sum"),
        )
        .sort_values("decile", ascending=False)
        .reset_index(drop=True)
    )
    total_trx = float(dec_summary["total_trx"].sum())
    total_hcps = int(dec_summary["hcp_count"].sum())

    dec_summary["pct_of_hcps"] = 100.0 * dec_summary["hcp_count"] / total_hcps
    dec_summary["pct_of_trx"] = 100.0 * dec_summary["total_trx"] / total_trx
    dec_summary["cum_pct_hcps"] = dec_summary["pct_of_hcps"].cumsum()
    dec_summary["cum_pct_trx"] = dec_summary["pct_of_trx"].cumsum()
    dec_summary["avg_trx_per_hcp"] = dec_summary["total_trx"] / dec_summary["hcp_count"]
    dec_summary["mounjaro_share_pct"] = 100.0 * dec_summary["mounjaro_trx"] / dec_summary["total_trx"]

    top3 = dec_summary[dec_summary["decile"] >= 8]
    top3_hcps = int(top3["hcp_count"].sum())
    top3_trx = int(top3["total_trx"].sum())
    d10 = dec_summary[dec_summary["decile"] == 10].iloc[0]

    # Exact Gini coefficient across all 182,661 active 2024 HCPs
    trx_sorted = np.sort(df_deciles["total_class_trx_2024"].to_numpy(dtype=np.float64))
    n = len(trx_sorted)
    cum_vals = np.cumsum(trx_sorted)
    gini = (n + 1 - 2 * np.sum(cum_vals) / cum_vals[-1]) / n

    return {
        "decile_table": dec_summary,
        "total_hcps_2024": total_hcps,
        "total_trx_2024": int(total_trx),
        "decile_10_hcps": int(d10["hcp_count"]),
        "decile_10_hcp_pct": round(float(d10["pct_of_hcps"]), 2),
        "decile_10_trx": int(d10["total_trx"]),
        "decile_10_trx_pct": round(float(d10["pct_of_trx"]), 2),
        "deciles_8_10_hcps": top3_hcps,
        "deciles_8_10_hcp_pct": round(100.0 * top3_hcps / total_hcps, 2),
        "deciles_8_10_trx": top3_trx,
        "deciles_8_10_trx_pct": round(100.0 * top3_trx / total_trx, 2),
        "gini_coefficient": round(float(gini), 4),
    }


def compute_territory_quadrants(df_territory: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Classify 50 US states + DC into 2x2 strategic territory quadrants."""
    us_states = df_territory[df_territory["territory_type"] == "US State / DC"].copy()

    med_trx_2024 = float(us_states["total_class_trx_2024"].median())
    med_mj_share = float(us_states["mounjaro_2024_share_pct"].median())
    med_mj_yoy = float(us_states["mounjaro_yoy_trx_growth_pct"].median())

    def classify(row) -> str:
        high_pot = row["total_class_trx_2024"] >= med_trx_2024
        high_share = row["mounjaro_2024_share_pct"] >= med_mj_share
        if high_pot and high_share:
            return "Star Markets"
        if high_pot and not high_share:
            return "High-Priority Attack"
        if not high_pot and high_share:
            return "Defend"
        return "Monitor"

    us_states["quadrant"] = us_states.apply(classify, axis=1)

    rho_share_growth, p_share_growth = stats.spearmanr(
        us_states["mounjaro_2024_share_pct"],
        us_states["mounjaro_yoy_trx_growth_pct"],
    )
    rho_trx_share, p_trx_share = stats.spearmanr(
        us_states["total_class_trx_2024"],
        us_states["mounjaro_2024_share_pct"],
    )

    quad_summary = (
        us_states.groupby("quadrant", as_index=False)
        .agg(
            state_count=("territory_state", "count"),
            total_class_trx_2024=("total_class_trx_2024", "sum"),
            ozempic_trx_2024=("ozempic_trx_2024", "sum"),
            mounjaro_trx_2024=("mounjaro_trx_2024", "sum"),
            decile_8_10_hcps=("decile_8_to_10_hcps_2024", "sum"),
            avg_mj_share_pct=("mounjaro_2024_share_pct", "mean"),
        )
    )
    quad_summary["avg_mj_share_pct"] = quad_summary["avg_mj_share_pct"].round(2)

    meta = {
        "us_state_dc_count": int(len(us_states)),
        "median_class_trx_2024": round(med_trx_2024, 1),
        "median_mounjaro_share_2024_pct": round(med_mj_share, 2),
        "median_mounjaro_yoy_growth_pct": round(med_mj_yoy, 2),
        "spearman_share_vs_yoy_rho": round(float(rho_share_growth), 4),
        "spearman_share_vs_yoy_p": round(float(p_share_growth), 6),
        "spearman_trx_vs_share_rho": round(float(rho_trx_share), 4),
        "spearman_trx_vs_share_p": round(float(p_trx_share), 6),
        "quadrant_summary": quad_summary,
        "attack_states": sorted(
            us_states.loc[us_states["quadrant"] == "High-Priority Attack", "territory_state"].tolist()
        ),
        "star_states": sorted(
            us_states.loc[us_states["quadrant"] == "Star Markets", "territory_state"].tolist()
        ),
    }
    return us_states, meta


def compute_switch_targets(df_deciles: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Identify Decile 8-10 Ozempic-dominant (>=80% share) HCPs and Top 200 switch targets."""
    pool = df_deciles[
        (df_deciles["decile"] >= 8) & (df_deciles["mounjaro_share_pct"] <= 20.0)
    ].copy()
    pool["ozempic_share_pct"] = (100.0 - pool["mounjaro_share_pct"]).round(2)
    pool = pool.sort_values(
        by=["ozempic_trx_2024", "mounjaro_trx_2024", "total_class_trx_2024"],
        ascending=[False, True, False],
    ).reset_index(drop=True)

    top200 = pool.head(200).copy()
    top200["target_rank"] = np.arange(1, len(top200) + 1)

    by_state = (
        top200.groupby("state", as_index=False)
        .agg(
            target_hcps=("npi", "count"),
            ozempic_trx_2024=("ozempic_trx_2024", "sum"),
            mounjaro_trx_2024=("mounjaro_trx_2024", "sum"),
            total_class_trx_2024=("total_class_trx_2024", "sum"),
        )
        .sort_values(["target_hcps", "ozempic_trx_2024"], ascending=False)
    )
    by_specialty = (
        top200.groupby("specialty", as_index=False)
        .agg(
            target_hcps=("npi", "count"),
            ozempic_trx_2024=("ozempic_trx_2024", "sum"),
            mounjaro_trx_2024=("mounjaro_trx_2024", "sum"),
            total_class_trx_2024=("total_class_trx_2024", "sum"),
        )
        .sort_values(["target_hcps", "ozempic_trx_2024"], ascending=False)
    )

    summary = {
        "decile_8_10_oz_dominant_pool_hcps": int(len(pool)),
        "decile_8_10_oz_dominant_zero_mj_hcps": int((pool["mounjaro_trx_2024"] == 0).sum()),
        "decile_8_10_oz_dominant_oz_trx": int(pool["ozempic_trx_2024"].sum()),
        "top200_total_class_trx": int(top200["total_class_trx_2024"].sum()),
        "top200_ozempic_trx": int(top200["ozempic_trx_2024"].sum()),
        "top200_mounjaro_trx": int(top200["mounjaro_trx_2024"].sum()),
        "top200_zero_mj_hcps": int((top200["mounjaro_trx_2024"] == 0).sum()),
        "top200_by_state": by_state,
        "top200_by_specialty": by_specialty,
    }
    return pool, top200, summary


def compute_what_if_model(
    df_exec: pd.DataFrame,
    df_switching: pd.DataFrame,
    pool_targets: pd.DataFrame,
    us_quadrants: pd.DataFrame,
) -> dict:
    """Build transparent What-If commercial opportunity & risk model grounded in verified 2024 cost/TRx."""
    mj_24 = df_exec[(df_exec["data_year"] == 2024) & (df_exec["brand_name"] == "Mounjaro")].iloc[0]
    oz_24 = df_exec[(df_exec["data_year"] == 2024) & (df_exec["brand_name"] == "Ozempic")].iloc[0]
    oz_23 = df_exec[(df_exec["data_year"] == 2023) & (df_exec["brand_name"] == "Ozempic")].iloc[0]

    mj_rev_per_trx_2024 = float(mj_24["gross_drug_cost"]) / float(mj_24["total_trx"])
    oz_rev_per_trx_2024 = float(oz_24["gross_drug_cost"]) / float(oz_24["total_trx"])

    attack_state_set = set(
        us_quadrants.loc[us_quadrants["quadrant"] == "High-Priority Attack", "territory_state"]
    )
    attack_targets = pool_targets[pool_targets["state"].isin(attack_state_set)].copy()

    attack_pool_hcps = int(len(attack_targets))
    attack_pool_oz_trx = int(attack_targets["ozempic_trx_2024"].sum())
    conversion_rate = 0.15
    incremental_mj_trx = round(attack_pool_oz_trx * conversion_rate)
    incremental_mj_rev = incremental_mj_trx * mj_rev_per_trx_2024
    mj_trx_lift_pct = 100.0 * incremental_mj_trx / float(mj_24["total_trx"])

    # Ozempic 2023->2024 attrition/churn from longitudinal HCP view
    churned = df_switching[
        df_switching["commercial_segment"] == "Churned / Dropped Below CMS Threshold (2024)"
    ]
    full_switch = df_switching[
        df_switching["commercial_segment"] == "Full Switch (Ozempic -> Mounjaro)"
    ]
    consolidated = df_switching[
        df_switching["commercial_segment"] == "Consolidated to Mounjaro (Dropped Ozempic)"
    ]

    oz_trx_lost_full_switch = int(full_switch["ozempic_trx_2023"].sum())
    oz_trx_lost_consolidated = int(consolidated["ozempic_trx_2023"].sum())
    oz_trx_lost_churned = int(churned["ozempic_trx_2023"].sum())

    competitive_switch_oz_loss = oz_trx_lost_full_switch + oz_trx_lost_consolidated
    total_exited_oz_loss = competitive_switch_oz_loss + oz_trx_lost_churned

    oz_23_total_trx = int(oz_23["total_trx"])
    oz_24_total_trx = int(oz_24["total_trx"])
    oz_24_total_cost = float(oz_24["gross_drug_cost"])

    comp_switch_rate = competitive_switch_oz_loss / oz_23_total_trx
    total_exit_rate = total_exited_oz_loss / oz_23_total_trx

    oz_trx_at_risk_comp_only = round(oz_24_total_trx * comp_switch_rate)
    oz_rev_at_risk_comp_only = oz_trx_at_risk_comp_only * oz_rev_per_trx_2024

    oz_trx_at_risk_total_churn = round(oz_24_total_trx * total_exit_rate)
    oz_rev_at_risk_total_churn = oz_trx_at_risk_total_churn * oz_rev_per_trx_2024

    return {
        "mounjaro_2024_avg_cost_per_trx": round(mj_rev_per_trx_2024, 2),
        "ozempic_2024_avg_cost_per_trx": round(oz_rev_per_trx_2024, 2),
        "lilly_upside": {
            "attack_states_count": len(attack_state_set),
            "attack_pool_hcps": attack_pool_hcps,
            "attack_pool_ozempic_trx_2024": attack_pool_oz_trx,
            "assumed_conversion_rate_pct": 15.0,
            "incremental_mounjaro_trx": int(incremental_mj_trx),
            "incremental_gross_revenue_usd": round(incremental_mj_rev, 2),
            "mounjaro_2024_trx_lift_pct": round(mj_trx_lift_pct, 2),
        },
        "ozempic_risk": {
            "ozempic_2023_trx": oz_23_total_trx,
            "ozempic_2024_trx": oz_24_total_trx,
            "ozempic_2024_gross_cost_usd": round(oz_24_total_cost, 2),
            "yoy_full_switch_oz_trx_lost": oz_trx_lost_full_switch,
            "yoy_consolidated_mj_oz_trx_lost": oz_trx_lost_consolidated,
            "yoy_competitive_switch_oz_trx_lost": competitive_switch_oz_loss,
            "yoy_churned_below_cms_oz_trx_lost": oz_trx_lost_churned,
            "yoy_total_exited_oz_trx_lost": total_exited_oz_loss,
            "competitive_switch_rate_pct": round(100.0 * comp_switch_rate, 2),
            "total_exit_churn_rate_pct": round(100.0 * total_exit_rate, 2),
            "projected_2025_trx_at_risk_comp_switch": int(oz_trx_at_risk_comp_only),
            "projected_2025_rev_at_risk_comp_switch_usd": round(oz_rev_at_risk_comp_only, 2),
            "projected_2025_trx_at_risk_total_churn": int(oz_trx_at_risk_total_churn),
            "projected_2025_rev_at_risk_total_churn_usd": round(oz_rev_at_risk_total_churn, 2),
        },
    }


def plot_yoy_market_share(df_exec: pd.DataFrame) -> None:
    """Chart 1: 2023 vs 2024 Brand TRx volume and market share shift."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw={"width_ratios": [1.15, 1]})

    years = [2023, 2024]
    oz = df_exec[df_exec["brand_name"] == "Ozempic"].sort_values("data_year")
    mj = df_exec[df_exec["brand_name"] == "Mounjaro"].sort_values("data_year")

    x = np.arange(len(years))
    width = 0.34
    oz_trx_m = oz["total_trx"].to_numpy(dtype=float) / 1e6
    mj_trx_m = mj["total_trx"].to_numpy(dtype=float) / 1e6

    bars_oz = ax1.bar(x - width / 2, oz_trx_m, width, label="Ozempic (Novo Nordisk)", color=PALETTE["ozempic"], edgecolor="none")
    bars_mj = ax1.bar(x + width / 2, mj_trx_m, width, label="Mounjaro (Eli Lilly)", color=PALETTE["mounjaro"], edgecolor="none")

    for i, bar in enumerate(bars_oz):
        h = bar.get_height()
        yoy = oz.iloc[i]["trx_yoy_growth_pct"]
        lbl = f"{h:.2f}M" if pd.isna(yoy) else f"{h:.2f}M\n(+{yoy:.1f}% YoY)"
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.18, lbl, ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=PALETTE["ozempic"])

    for i, bar in enumerate(bars_mj):
        h = bar.get_height()
        yoy = mj.iloc[i]["trx_yoy_growth_pct"]
        lbl = f"{h:.2f}M" if pd.isna(yoy) else f"{h:.2f}M\n(+{yoy:.1f}% YoY)"
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.18, lbl, ha="center", va="bottom", fontsize=9.5, fontweight="bold", color=PALETTE["mounjaro"])

    ax1.set_title("Total Prescription Volume (TRx)", pad=12)
    ax1.set_xticks(x)
    ax1.set_xticklabels(["CY2023", "CY2024"], fontsize=11, fontweight="bold")
    ax1.set_ylabel("Total Claims / TRx (Millions)")
    ax1.set_ylim(0, max(oz_trx_m) * 1.24)
    ax1.yaxis.grid(True, linestyle="--", alpha=0.6, color=PALETTE["grid"])
    ax1.set_axisbelow(True)
    ax1.spines[["top", "right"]].set_visible(False)
    ax1.legend(frameon=False, loc="upper left")

    # Right panel: 100% stacked market share %
    oz_sh = oz["trx_market_share_pct"].to_numpy(dtype=float)
    mj_sh = mj["trx_market_share_pct"].to_numpy(dtype=float)

    ax2.bar(x, oz_sh, width=0.48, label="Ozempic Share %", color=PALETTE["ozempic"])
    ax2.bar(x, mj_sh, width=0.48, bottom=oz_sh, label="Mounjaro Share %", color=PALETTE["mounjaro"])

    for i in range(len(years)):
        ax2.text(x[i], oz_sh[i] / 2, f"{oz_sh[i]:.2f}%", ha="center", va="center", color="white", fontsize=11.5, fontweight="bold")
        ax2.text(x[i], oz_sh[i] + mj_sh[i] / 2, f"{mj_sh[i]:.2f}%", ha="center", va="center", color="white", fontsize=11.5, fontweight="bold")

    ax2.annotate(
        "+12.93 pp\nMounjaro Share Gain",
        xy=(1, 84),
        xytext=(0.5, 92),
        ha="center",
        fontsize=9.5,
        fontweight="bold",
        color=PALETTE["mounjaro"],
        bbox=dict(boxstyle="round,pad=0.3", fc="#FFF7ED", ec=PALETTE["mounjaro"], lw=1),
    )

    ax2.set_title("GLP-1 Class TRx Market Share (%)", pad=12)
    ax2.set_xticks(x)
    ax2.set_xticklabels(["CY2023", "CY2024"], fontsize=11, fontweight="bold")
    ax2.set_ylabel("Share of Class TRx (%)")
    ax2.set_ylim(0, 108)
    ax2.spines[["top", "right"]].set_visible(False)

    fig.suptitle("GLP-1 Medicare Part D Brand Trajectory: Mounjaro Surges +208.6% YoY", fontsize=15, fontweight="bold", y=1.03, color=PALETTE["text"])
    add_source_footer(fig, "Total Class TRx grew +84.3% YoY (7.94M -> 14.63M)")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "01_yoy_market_share.png")
    plt.close(fig)


def plot_decile_pareto(pareto: dict) -> None:
    """Chart 2: True Pharma Volume Deciles (10->1) HCP count vs cumulative TRx %."""
    dec = pareto["decile_table"].sort_values("decile", ascending=False).reset_index(drop=True)
    x = np.arange(len(dec))
    labels = [f"D{int(d)}" for d in dec["decile"]]

    fig, ax1 = plt.subplots(figsize=(12.5, 6))
    bar_colors = [PALETTE["mounjaro"] if d >= 8 else "#94A3B8" for d in dec["decile"]]
    bars = ax1.bar(x, dec["hcp_count"], width=0.62, color=bar_colors, alpha=0.92, label="Active HCPs in Decile")

    for i, bar in enumerate(bars):
        cnt = int(dec.iloc[i]["hcp_count"])
        y_pos = bar.get_height() + 1200 if dec.iloc[i]["decile"] > 1 else bar.get_height() - 4200
        va_align = "bottom" if dec.iloc[i]["decile"] > 1 else "top"
        txt_color = (
            PALETTE["mounjaro"] if dec.iloc[i]["decile"] >= 8
            else ("white" if dec.iloc[i]["decile"] == 1 else PALETTE["muted"])
        )
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            y_pos,
            f"{cnt:,}",
            ha="center",
            va=va_align,
            fontsize=9,
            fontweight="bold" if (dec.iloc[i]["decile"] >= 8 or dec.iloc[i]["decile"] == 1) else "normal",
            color=txt_color,
        )

    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=10.5, fontweight="bold")
    ax1.set_xlabel("True Pharma Volume Decile (Each Decile = 10.0% of Total 2024 GLP-1 TRx)")
    ax1.set_ylabel("Number of Active Prescribers (HCPs)")
    ax1.set_ylim(0, dec["hcp_count"].max() * 1.22)
    ax1.yaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ax1.yaxis.grid(True, linestyle="--", alpha=0.5, color=PALETTE["grid"])
    ax1.set_axisbelow(True)
    ax1.spines[["top"]].set_visible(False)

    ax2 = ax1.twinx()
    ax2.plot(x, dec["cum_pct_trx"], color=PALETTE["ozempic"], marker="o", linewidth=2.6, markersize=7, label="Cumulative % of Class TRx")
    ax2.set_ylabel("Cumulative % of 2024 Total Class TRx", color=PALETTE["ozempic"])
    ax2.set_ylim(0, 114)
    ax2.spines[["top"]].set_visible(False)

    for i, pct in enumerate(dec["cum_pct_trx"]):
        ax2.text(x[i], pct + 2.5, f"{pct:.0f}%", ha="center", va="bottom", fontsize=9, fontweight="bold", color=PALETTE["ozempic"])

    callout = (
        f"Pareto Concentration (CY2024)\n"
        f"• Decile 10: {pareto['decile_10_hcps']:,} HCPs ({pareto['decile_10_hcp_pct']:.2f}%) = 10.0% of TRx\n"
        f"• Deciles 8–10: {pareto['deciles_8_10_hcps']:,} HCPs ({pareto['deciles_8_10_hcp_pct']:.2f}%) = {pareto['deciles_8_10_trx_pct']:.1f}% of TRx\n"
        f"• Gini Coefficient: {pareto['gini_coefficient']:.3f}"
    )
    ax1.text(
        0.02, 0.80, callout, transform=ax1.transAxes,
        fontsize=9.5, va="top", color=PALETTE["text"],
        bbox=dict(boxstyle="round,pad=0.5", fc="#FFF7ED", ec=PALETTE["mounjaro"], lw=1.2),
    )

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, frameon=False, loc="upper left", bbox_to_anchor=(0.01, 0.99))

    ax1.set_title("True Volume-Based HCP Deciling (CY2024): 5.7% of Doctors Drive 30.0% of Volume", pad=14)
    add_source_footer(fig, "182,661 active 2024 HCPs | 14,625,380 total TRx")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "02_hcp_decile_pareto.png")
    plt.close(fig)


def plot_switching_breakdown(df_switching: pd.DataFrame) -> None:
    """Chart 3: Longitudinal 2023->2024 HCP commercial segment breakdown."""
    seg = (
        df_switching.groupby("commercial_segment", as_index=False)
        .agg(
            hcp_count=("npi", "count"),
            net_trx_change=("net_trx_change", "sum"),
            mounjaro_trx_2024=("mounjaro_trx_2024", "sum"),
        )
        .sort_values("hcp_count", ascending=True)
        .reset_index(drop=True)
    )

    color_map = {
        "Dual Adopter (Added Mounjaro)": PALETTE["mounjaro"],
        "Full Switch (Ozempic -> Mounjaro)": PALETTE["attack"],
        "Consolidated to Mounjaro (Dropped Ozempic)": PALETTE["attack"],
        "Established Dual Prescriber (23 & 24)": PALETTE["accent"],
        "Ozempic Loyal (23 & 24)": PALETTE["ozempic"],
        "Mounjaro Loyal (23 & 24)": "#F59E0B",
        "New GLP-1 Prescriber (2024)": PALETTE["star"],
        "Churned / Dropped Below CMS Threshold (2024)": PALETTE["monitor"],
        "Shifted / Added Ozempic (2024)": "#0EA5E9",
    }
    colors = [color_map.get(s, PALETTE["muted"]) for s in seg["commercial_segment"]]

    fig, ax = plt.subplots(figsize=(12.5, 6.2))
    y = np.arange(len(seg))
    bars = ax.barh(y, seg["hcp_count"], height=0.64, color=colors, alpha=0.92)

    for i, bar in enumerate(bars):
        row = seg.iloc[i]
        cnt = int(row["hcp_count"])
        pct = 100.0 * cnt / len(df_switching)
        net_trx = int(row["net_trx_change"])
        sign = "+" if net_trx >= 0 else ""
        label = f" {cnt:,} HCPs ({pct:.1f}%)  |  Net TRx: {sign}{net_trx:,}"
        ax.text(bar.get_width() + 600, bar.get_y() + bar.get_height() / 2, label, va="center", ha="left", fontsize=9.2, color=PALETTE["text"])

    ax.set_yticks(y)
    ax.set_yticklabels(seg["commercial_segment"], fontsize=10, fontweight="bold")
    ax.set_xlabel("Number of Prescribers (HCPs)")
    ax.set_xlim(0, seg["hcp_count"].max() * 1.42)
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}"))
    ax.xaxis.grid(True, linestyle="--", alpha=0.5, color=PALETTE["grid"])
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)

    ax.set_title("Longitudinal Prescriber Switching (2023 -> 2024): 36,016 Ozempic-Only HCPs Added Mounjaro", pad=14)
    add_source_footer(fig, "Total cohort: 196,866 unique NPIs across CY2023–CY2024")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "03_doctor_switching_breakdown.png")
    plt.close(fig)


def plot_territory_quadrant(us_states: pd.DataFrame, meta: dict) -> None:
    """Chart 4: 2x2 Strategic Territory Quadrant (Class TRx Potential vs Mounjaro 2024 Share %)."""
    fig, ax = plt.subplots(figsize=(13, 7.2))

    q_colors = {
        "Star Markets": PALETTE["star"],
        "High-Priority Attack": PALETTE["attack"],
        "Defend": PALETTE["defend"],
        "Monitor": PALETTE["monitor"],
    }

    med_x = meta["median_class_trx_2024"] / 1000.0
    med_y = meta["median_mounjaro_share_2024_pct"]

    for q_name, q_color in q_colors.items():
        sub = us_states[us_states["quadrant"] == q_name]
        ax.scatter(
            sub["total_class_trx_2024"] / 1000.0,
            sub["mounjaro_2024_share_pct"],
            s=np.clip(sub["decile_8_to_10_hcps_2024"] * 0.9, 55, 850),
            color=q_color,
            alpha=0.78,
            edgecolors="white",
            linewidth=1.2,
            label=f"{q_name} ({len(sub)} states)",
        )

    ax.axvline(med_x, color=PALETTE["muted"], linestyle="--", linewidth=1.3, alpha=0.8)
    ax.axhline(med_y, color=PALETTE["muted"], linestyle="--", linewidth=1.3, alpha=0.8)

    # Smart selective labeling for top/notable states + all High-Priority Attack & Star leaders
    highlight = set(
        us_states.sort_values("total_class_trx_2024", ascending=False).head(18)["territory_state"]
    ) | set(
        us_states.sort_values("mounjaro_2024_share_pct", ascending=False).head(5)["territory_state"]
    ) | set(
        us_states.sort_values("mounjaro_2024_share_pct", ascending=True).head(4)["territory_state"]
    )

    custom_offsets = {
        "NY": (0, -1.35),
        "PA": (0, -1.35),
        "NC": (0, -1.35),
        "CA": (0, 1.05),
        "TX": (0, 1.05),
        "FL": (0, 1.05),
        "UT": (0, -1.35),
        "MO": (-16, -1.25),
        "NJ": (18, 0.95),
        "AR": (-15, 0.95),
        "VA": (16, -0.95),
        "MA": (-18, -1.05),
        "AZ": (18, 0.85),
    }

    for _, row in us_states.iterrows():
        st = row["territory_state"]
        if st in highlight:
            x_val = row["total_class_trx_2024"] / 1000.0
            y_val = row["mounjaro_2024_share_pct"]
            dx, dy = custom_offsets.get(st, (0, 0.85))
            ax.text(x_val + dx, y_val + dy, st, fontsize=8.8, fontweight="bold", ha="center", color=PALETTE["text"])

    x_max = (us_states["total_class_trx_2024"].max() / 1000.0) * 1.10
    y_min = us_states["mounjaro_2024_share_pct"].min() - 3.5
    y_max = us_states["mounjaro_2024_share_pct"].max() + 4.0

    ax.text(x_max * 0.98, y_max - 1.2, "STAR MARKETS\n(High TRx, High Mounjaro Share)", ha="right", va="top", fontsize=9.5, fontweight="bold", color=PALETTE["star"])
    ax.text(x_max * 0.98, y_min + 1.2, "HIGH-PRIORITY ATTACK\n(High TRx, Low Mounjaro Share — Switch Opportunity)", ha="right", va="bottom", fontsize=9.5, fontweight="bold", color=PALETTE["attack"])
    ax.text(12, y_max - 1.2, "DEFEND\n(Lower TRx, High Share)", ha="left", va="top", fontsize=9, fontweight="bold", color=PALETTE["defend"])
    ax.text(12, y_min + 1.2, "MONITOR\n(Lower TRx, Lower Share)", ha="left", va="bottom", fontsize=9, fontweight="bold", color=PALETTE["monitor"])

    ax.set_xlim(-30, x_max)
    ax.set_ylim(y_min, y_max)
    ax.set_xlabel("2024 Total GLP-1 Class Volume (Thousands of TRx)")
    ax.set_ylabel("Mounjaro 2024 Market Share (%)")
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("{x:,.0f}K"))
    ax.grid(True, linestyle=":", alpha=0.5, color=PALETTE["grid"])
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=True, facecolor="white", edgecolor=PALETTE["grid"], loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.07))

    fig.suptitle(
        f"US Territory Strategic Quadrant (CY2024): Medians = {med_x:,.0f}K TRx & {med_y:.2f}% Mounjaro Share",
        fontsize=14.5, fontweight="bold", y=1.03, color=PALETTE["text"],
    )
    add_source_footer(fig, "50 US States + DC (bubble size = Decile 8–10 HCP count)")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "04_territory_quadrant_states.png")
    plt.close(fig)


def plot_specialty_shift(df_spec: pd.DataFrame) -> None:
    """Chart 5: Top 10 specialties Mounjaro share shift (2023 -> 2024) + market weight."""
    top10 = df_spec.sort_values("total_trx_2024", ascending=False).head(10).copy()
    top10 = top10.sort_values("mounjaro_share_2024_pct", ascending=True).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(12.5, 6.2))
    y = np.arange(len(top10))

    for i, row in top10.iterrows():
        s23 = float(row["mounjaro_share_2023_pct"])
        s24 = float(row["mounjaro_share_2024_pct"])
        shift = float(row["mounjaro_share_shift_pp"])
        mkt = float(row["glp1_market_share_2024_pct"])

        ax.plot([s23, s24], [i, i], color="#CBD5E1", linewidth=3.2, zorder=1)
        ax.text(
            s24 + 0.8,
            i,
            f"{s24:.1f}% (+{shift:.1f} pp)  |  {mkt:.1f}% of GLP-1 TRx",
            va="center",
            ha="left",
            fontsize=9.2,
            color=PALETTE["text"],
            fontweight="bold" if shift >= 13.0 else "normal",
        )

    ax.scatter(top10["mounjaro_share_2023_pct"], y, s=95, color=PALETTE["ozempic"], zorder=3, label="2023 Mounjaro Share %")
    ax.scatter(top10["mounjaro_share_2024_pct"], y, s=115, color=PALETTE["mounjaro"], zorder=4, label="2024 Mounjaro Share %")

    ax.set_yticks(y)
    ax.set_yticklabels(top10["specialty"], fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Mounjaro Share of GLP-1 Class TRx (%)")
    ax.set_xlim(5, 56)
    ax.xaxis.grid(True, linestyle="--", alpha=0.5, color=PALETTE["grid"])
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right")

    ax.set_title("Top 10 Specialties: Endocrinology Leads Mounjaro Adoption (36.7%, +15.9 pp YoY)", pad=14)
    add_source_footer(fig, "Top 10 specialties by 2024 total GLP-1 TRx")
    plt.tight_layout()
    fig.savefig(CHARTS_DIR / "05_specialty_mounjaro_shift.png")
    plt.close(fig)


def export_powerbi_csvs(
    data: dict[str, pd.DataFrame],
    us_quadrants: pd.DataFrame,
    top200: pd.DataFrame,
) -> None:
    """Export star schema tables, views, quadrants, and Top 200 targets to powerbi/data_exports/."""
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    exports = {
        "dim_brand.csv": data["dim_brand"],
        "dim_hcp.csv": data["dim_hcp"],
        "fact_rx.csv": data["fact_rx"],
        "vw_exec_yoy_summary.csv": data["exec_yoy"],
        "vw_hcp_deciles_2024.csv": data["deciles_2024"],
        "vw_hcp_switching_23_24.csv": data["switching"],
        "vw_territory_state_matrix.csv": data["territory"],
        "vw_specialty_performance.csv": data["specialty"],
        "territory_quadrants_2024.csv": us_quadrants,
        "top_200_switch_targets.csv": top200,
    }
    for filename, df in exports.items():
        out_path = EXPORTS_DIR / filename
        df.to_csv(out_path, index=False)
        print(f"Exported {out_path} ({len(df):,} rows)")


def main() -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    configure_matplotlib()

    engine = get_engine()
    data = load_views_and_tables(engine)

    pareto = compute_pareto_analysis(data["deciles_2024"])
    us_quadrants, quad_meta = compute_territory_quadrants(data["territory"])
    pool_targets, top200, targets_meta = compute_switch_targets(data["deciles_2024"])
    what_if = compute_what_if_model(
        data["exec_yoy"],
        data["switching"],
        pool_targets,
        us_quadrants,
    )

    print("\n=== PARETO CONCENTRATION (CY2024) ===")
    print(f"Decile 10: {pareto['decile_10_hcps']:,} HCPs ({pareto['decile_10_hcp_pct']}%) -> {pareto['decile_10_trx']:,} TRx ({pareto['decile_10_trx_pct']}%)")
    print(f"Deciles 8-10: {pareto['deciles_8_10_hcps']:,} HCPs ({pareto['deciles_8_10_hcp_pct']}%) -> {pareto['deciles_8_10_trx']:,} TRx ({pareto['deciles_8_10_trx_pct']}%)")
    print(f"Gini Coefficient: {pareto['gini_coefficient']}")

    print("\n=== TERRITORY 2x2 QUADRANTS (50 STATES + DC) ===")
    print(f"Medians -> Class TRx: {quad_meta['median_class_trx_2024']:,.1f} | Mounjaro Share: {quad_meta['median_mounjaro_share_2024_pct']}% | Mounjaro YoY Growth: {quad_meta['median_mounjaro_yoy_growth_pct']}%")
    print(f"Spearman (Share vs YoY Growth): rho={quad_meta['spearman_share_vs_yoy_rho']}, p={quad_meta['spearman_share_vs_yoy_p']}")
    print(f"Spearman (Class TRx vs Share):  rho={quad_meta['spearman_trx_vs_share_rho']}, p={quad_meta['spearman_trx_vs_share_p']}")
    print(quad_meta["quadrant_summary"].to_string(index=False))
    print("High-Priority Attack States:", ", ".join(quad_meta["attack_states"]))
    print("Star Markets States:", ", ".join(quad_meta["star_states"]))

    print("\n=== TOP 200 HIGH-VALUE SWITCH TARGETS (DECILE 8-10, >=80% OZEMPIC SHARE) ===")
    print(f"Full Decile 8-10 Ozempic-Dominant Pool: {targets_meta['decile_8_10_oz_dominant_pool_hcps']:,} HCPs ({targets_meta['decile_8_10_oz_dominant_zero_mj_hcps']:,} with 0 Mounjaro TRx) | {targets_meta['decile_8_10_oz_dominant_oz_trx']:,} Ozempic TRx")
    print(f"Top 200 Targets: {targets_meta['top200_total_class_trx']:,} Total TRx | {targets_meta['top200_ozempic_trx']:,} Ozempic TRx | {targets_meta['top200_mounjaro_trx']:,} Mounjaro TRx | {targets_meta['top200_zero_mj_hcps']} with 0 Mounjaro TRx")
    print("\nTop 10 States in Top 200 Switch Targets:")
    print(targets_meta["top200_by_state"].head(10).to_string(index=False))
    print("\nSpecialties in Top 200 Switch Targets:")
    print(targets_meta["top200_by_specialty"].to_string(index=False))

    print("\n=== WHAT-IF COMMERCIAL OPPORTUNITY & RISK MODEL ===")
    print(json.dumps(what_if, indent=2))

    # Generate 5 consulting-grade charts
    plot_yoy_market_share(data["exec_yoy"])
    plot_decile_pareto(pareto)
    plot_switching_breakdown(data["switching"])
    plot_territory_quadrant(us_quadrants, quad_meta)
    plot_specialty_shift(data["specialty"])
    print(f"\nSaved 5 high-DPI charts to {CHARTS_DIR}")

    # Export Power BI CSVs
    export_powerbi_csvs(data, us_quadrants, top200)

    # Save structured verified metrics JSON for documentation traceability
    verified_summary = {
        "exec_yoy": data["exec_yoy"].to_dict(orient="records"),
        "pareto": {k: (v.to_dict(orient="records") if isinstance(v, pd.DataFrame) else v) for k, v in pareto.items()},
        "territory_quadrants": {
            **{k: (v.to_dict(orient="records") if isinstance(v, pd.DataFrame) else v) for k, v in quad_meta.items()},
            "all_us_states": us_quadrants.to_dict(orient="records"),
        },
        "switching_summary": (
            data["switching"]
            .groupby("commercial_segment", as_index=False)
            .agg(
                hcp_count=("npi", "count"),
                ozempic_trx_2023=("ozempic_trx_2023", "sum"),
                mounjaro_trx_2023=("mounjaro_trx_2023", "sum"),
                ozempic_trx_2024=("ozempic_trx_2024", "sum"),
                mounjaro_trx_2024=("mounjaro_trx_2024", "sum"),
                net_trx_change=("net_trx_change", "sum"),
            )
            .sort_values("hcp_count", ascending=False)
            .to_dict(orient="records")
        ),
        "top_15_specialties": data["specialty"].head(15).to_dict(orient="records"),
        "switch_targets": {
            k: (v.to_dict(orient="records") if isinstance(v, pd.DataFrame) else v)
            for k, v in targets_meta.items()
        },
        "what_if_model": what_if,
    }
    METRICS_PATH.write_text(json.dumps(verified_summary, indent=2, default=str), encoding="utf-8")
    print(f"Saved verified metrics JSON to {METRICS_PATH}")


if __name__ == "__main__":
    main()
