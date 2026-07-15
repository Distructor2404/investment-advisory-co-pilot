import pandas as pd
from langchain_core.tools import tool

from tools.portfolio_tools import _load_data


@tool
def get_concentration_risk(client_id: str) -> str:
    """Analyse concentration risk for a client's portfolio. Flags any single holding or sector exceeding recommended thresholds (10% per holding, 30% per sector)."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."

    client_df["invested_value"] = client_df["quantity"] * client_df["purchase_price"]
    total = client_df["invested_value"].sum()

    lines = [f"Concentration Risk Analysis for {client_id} (Total: ${total:,.2f})", ""]

    # Per-holding concentration
    holding_threshold = 10.0
    lines.append("**Single-Holding Concentration (threshold: 10%):**")
    flagged_holdings = []
    for _, r in client_df.sort_values("invested_value", ascending=False).iterrows():
        pct = r["invested_value"] / total * 100
        if pct >= holding_threshold and r["symbol"] != "CASH":
            flagged_holdings.append((r["symbol"], r["security_name"], pct, r["invested_value"]))
    if flagged_holdings:
        for sym, name, pct, val in flagged_holdings:
            lines.append(f"- ⚠ {sym} ({name}): {pct:.1f}% (${val:,.2f}) — exceeds {holding_threshold}%")
    else:
        lines.append("- No single non-cash holding exceeds 10%. Portfolio is well-diversified at the holding level.")

    # Sector concentration
    sector_threshold = 30.0
    lines.append("")
    lines.append("**Sector Concentration (threshold: 30%):**")
    sector_agg = client_df[client_df["symbol"] != "CASH"].groupby("sector")["invested_value"].sum().sort_values(ascending=False)
    non_cash_total = sector_agg.sum()
    flagged_sectors = []
    for sector, val in sector_agg.items():
        pct = val / non_cash_total * 100 if non_cash_total > 0 else 0
        if pct >= sector_threshold:
            flagged_sectors.append((sector, pct, val))
    if flagged_sectors:
        for sector, pct, val in flagged_sectors:
            lines.append(f"- ⚠ {sector}: {pct:.1f}% of invested assets (${val:,.2f}) — exceeds {sector_threshold}%")
    else:
        lines.append("- No sector exceeds 30% of invested assets. Sector diversification is healthy.")

    return "\n".join(lines)


@tool
def get_diversification_score(client_id: str) -> str:
    """Calculate a diversification score for a client's portfolio based on number of holdings, sectors, asset classes, and the Herfindahl-Hirschman Index (HHI)."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."

    client_df["invested_value"] = client_df["quantity"] * client_df["purchase_price"]
    total = client_df["invested_value"].sum()

    non_cash = client_df[client_df["symbol"] != "CASH"]
    n_holdings = len(non_cash)
    n_sectors = non_cash["sector"].nunique()
    n_asset_classes = non_cash["asset_class"].nunique()

    # HHI on holdings (lower = more diversified, max 10000 = single holding)
    weights = (non_cash["invested_value"] / non_cash["invested_value"].sum() * 100)
    hhi = (weights ** 2).sum()

    # Cash allocation
    cash_row = client_df[client_df["symbol"] == "CASH"]
    cash_pct = (cash_row["invested_value"].sum() / total * 100) if not cash_row.empty else 0

    # Score: 0-100 scale
    holding_score = min(n_holdings / 10 * 25, 25)
    sector_score = min(n_sectors / 6 * 25, 25)
    hhi_score = max(0, 25 - (hhi - 500) / 200) if hhi > 500 else 25
    cash_score = 25 if 5 <= cash_pct <= 20 else max(0, 25 - abs(cash_pct - 12.5) * 1.5)
    total_score = holding_score + sector_score + hhi_score + cash_score

    lines = [
        f"Diversification Score for {client_id}: **{total_score:.0f}/100**",
        "",
        f"- Holdings: {n_holdings} positions (score: {holding_score:.0f}/25)",
        f"- Sectors: {n_sectors} unique sectors (score: {sector_score:.0f}/25)",
        f"- HHI: {hhi:.0f} (score: {hhi_score:.0f}/25) — {'Well diversified' if hhi < 1500 else 'Moderate' if hhi < 2500 else 'Concentrated'}",
        f"- Cash: {cash_pct:.1f}% (score: {cash_score:.0f}/25) — {'Healthy' if 5 <= cash_pct <= 20 else 'Too high' if cash_pct > 20 else 'Low'}",
        f"- Asset Classes: {n_asset_classes}",
    ]
    return "\n".join(lines)


@tool
def get_portfolio_risk_metrics(client_id: str) -> str:
    """Compute portfolio-level risk metrics: total invested, cash ratio, top-heavy ratio, and asset class balance for a client."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."

    client_df["invested_value"] = client_df["quantity"] * client_df["purchase_price"]
    total = client_df["invested_value"].sum()
    non_cash = client_df[client_df["symbol"] != "CASH"].sort_values("invested_value", ascending=False)
    cash_val = client_df[client_df["symbol"] == "CASH"]["invested_value"].sum()

    # Top-5 concentration
    top5_val = non_cash.head(5)["invested_value"].sum()
    top5_pct = top5_val / total * 100 if total > 0 else 0

    # Asset class breakdown (equity vs bonds vs cash vs other)
    equity_keywords = ["stock", "equity", "etf", "growth", "dividend", "cap", "market"]
    bond_keywords = ["bond"]

    def classify(ac: str) -> str:
        ac_lower = ac.lower()
        if any(k in ac_lower for k in bond_keywords):
            return "Fixed Income"
        if "cash" in ac_lower:
            return "Cash"
        if any(k in ac_lower for k in equity_keywords):
            return "Equity"
        return "Other"

    client_df["risk_class"] = client_df["asset_class"].apply(classify)
    class_agg = client_df.groupby("risk_class")["invested_value"].sum()

    lines = [
        f"Risk Metrics for {client_id}",
        "",
        f"**Portfolio Value (at cost):** ${total:,.2f}",
        f"**Cash Allocation:** ${cash_val:,.2f} ({cash_val/total*100:.1f}%)",
        f"**Top-5 Holdings:** {top5_pct:.1f}% of portfolio",
        "",
        "**Risk Class Breakdown:**",
    ]
    for rc in ["Equity", "Fixed Income", "Cash", "Other"]:
        if rc in class_agg.index:
            val = class_agg[rc]
            lines.append(f"- {rc}: ${val:,.2f} ({val/total*100:.1f}%)")

    # Risk flags
    lines.append("")
    lines.append("**Risk Flags:**")
    flags = []
    if cash_val / total * 100 < 5:
        flags.append("Low cash reserves (<5%) — limited liquidity buffer")
    if cash_val / total * 100 > 30:
        flags.append("High cash drag (>30%) — potential opportunity cost")
    if top5_pct > 60:
        flags.append(f"Top-heavy portfolio — top 5 holdings represent {top5_pct:.0f}%")
    if "Fixed Income" not in class_agg.index or class_agg.get("Fixed Income", 0) / total * 100 < 5:
        flags.append("Minimal fixed-income allocation — higher volatility exposure")
    if not flags:
        flags.append("No major risk flags detected.")
    for f in flags:
        lines.append(f"- {f}")

    return "\n".join(lines)
