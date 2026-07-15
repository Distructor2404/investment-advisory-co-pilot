import pandas as pd
from langchain_core.tools import tool

from db.portfolio_db import load_portfolios_df


def _load_data() -> pd.DataFrame:
    """Load portfolio data from Postgres. Queried fresh so DB is the source of truth."""
    return load_portfolios_df()


def _valid_client_ids() -> set[str]:
    df = _load_data()
    if df.empty:
        return set()
    return set(df["client_id"].unique())


@tool
def get_holdings(client_id: str) -> str:
    """Get all current holdings for a specific client. Returns a list of positions with symbol, security name, asset class, quantity, purchase date, purchase price, and sector."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id]
    if client_df.empty:
        return f"No holdings found for client {client_id}."
    records = client_df.to_dict("records")
    lines = []
    for r in records:
        lines.append(
            f"- **{r['symbol']}** ({r['security_name']}): {r['quantity']} shares | "
            f"Asset Class: {r['asset_class']} | Sector: {r['sector']} | "
            f"Purchase Price: ${r['purchase_price']:.2f} | Purchase Date: {r['purchase_date']}"
        )
    return f"Holdings for {client_id} ({len(records)} positions):\n" + "\n".join(lines)


@tool
def get_portfolio_summary(client_id: str) -> str:
    """Get a portfolio summary for a client including total invested value and allocation percentages by position."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."
    client_df["invested_value"] = client_df["quantity"] * client_df["purchase_price"]
    total = client_df["invested_value"].sum()
    client_df["allocation_pct"] = (client_df["invested_value"] / total * 100).round(2)
    lines = [f"Portfolio Summary for {client_id}:", f"Total Invested Value: ${total:,.2f}", ""]
    for _, r in client_df.sort_values("invested_value", ascending=False).iterrows():
        lines.append(
            f"- {r['symbol']} ({r['security_name']}): ${r['invested_value']:,.2f} ({r['allocation_pct']}%)"
        )
    return "\n".join(lines)


@tool
def get_holding_detail(client_id: str, symbol: str) -> str:
    """Get detailed information about a specific holding for a client, identified by stock symbol."""
    df = _load_data()
    match = df[(df["client_id"] == client_id) & (df["symbol"] == symbol.upper())]
    if match.empty:
        return f"No holding found for symbol {symbol} in client {client_id}'s portfolio."
    r = match.iloc[0]
    invested = r["quantity"] * r["purchase_price"]
    return (
        f"Holding Detail — {r['symbol']} ({r['security_name']})\n"
        f"Client: {client_id}\n"
        f"Asset Class: {r['asset_class']}\n"
        f"Sector: {r['sector']}\n"
        f"Quantity: {r['quantity']}\n"
        f"Purchase Date: {r['purchase_date']}\n"
        f"Purchase Price: ${r['purchase_price']:.2f}\n"
        f"Total Invested: ${invested:,.2f}"
    )


@tool
def get_sector_allocation(client_id: str) -> str:
    """Get the sector-wise allocation breakdown for a client's portfolio."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."
    client_df["invested_value"] = client_df["quantity"] * client_df["purchase_price"]
    total = client_df["invested_value"].sum()
    sector_agg = (
        client_df.groupby("sector")["invested_value"]
        .sum()
        .sort_values(ascending=False)
    )
    lines = [f"Sector Allocation for {client_id} (Total: ${total:,.2f}):", ""]
    for sector, value in sector_agg.items():
        pct = value / total * 100
        lines.append(f"- {sector}: ${value:,.2f} ({pct:.1f}%)")
    return "\n".join(lines)


@tool
def get_asset_class_allocation(client_id: str) -> str:
    """Get the asset-class-wise allocation breakdown for a client's portfolio."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."
    client_df["invested_value"] = client_df["quantity"] * client_df["purchase_price"]
    total = client_df["invested_value"].sum()
    ac_agg = (
        client_df.groupby("asset_class")["invested_value"]
        .sum()
        .sort_values(ascending=False)
    )
    lines = [f"Asset Class Allocation for {client_id} (Total: ${total:,.2f}):", ""]
    for ac, value in ac_agg.items():
        pct = value / total * 100
        lines.append(f"- {ac}: ${value:,.2f} ({pct:.1f}%)")
    return "\n".join(lines)
