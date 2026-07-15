import yfinance as yf
from langchain_core.tools import tool

from tools.portfolio_tools import _load_data


def _yf_symbol(symbol: str) -> str:
    """Normalise a ticker for yfinance (e.g. BRK.B -> BRK-B)."""
    return symbol.upper().replace(".", "-")


def _current_price(symbol: str) -> float | None:
    """Fetch the latest market price for a symbol. Returns None on failure."""
    if symbol.upper() == "CASH":
        return None
    try:
        ticker = yf.Ticker(_yf_symbol(symbol))
        info = ticker.info
        price = (
            info.get("currentPrice")
            or info.get("regularMarketPrice")
            or info.get("previousClose")
        )
        if price is None:
            hist = ticker.history(period="5d")
            if not hist.empty:
                price = float(hist["Close"].iloc[-1])
        return float(price) if price is not None else None
    except Exception:
        return None


@tool
def get_position_performance(client_id: str, symbol: str) -> str:
    """Analyse how a specific holding has performed since purchase for a client.
    Compares purchase price to the current market price and reports absolute and
    percentage gain/loss. Use for questions like 'How has my Microsoft position
    performed since purchase?'."""
    df = _load_data()
    match = df[(df["client_id"] == client_id) & (df["symbol"] == symbol.upper())]
    if match.empty:
        return f"No holding found for symbol {symbol} in client {client_id}'s portfolio."

    r = match.iloc[0]
    qty = float(r["quantity"])
    purchase_price = float(r["purchase_price"])
    invested = qty * purchase_price

    if r["symbol"] == "CASH":
        return (
            f"{r['security_name']} is a cash-equivalent position of ${invested:,.2f}. "
            f"Cash holdings do not have market-driven returns."
        )

    current = _current_price(r["symbol"])
    if current is None:
        return (
            f"Could not fetch a current market price for {r['symbol']}. "
            f"Purchase price was ${purchase_price:,.2f} on {r['purchase_date']}."
        )

    current_value = qty * current
    gain = current_value - invested
    gain_pct = (gain / invested * 100) if invested else 0.0

    return (
        f"Performance — {r['symbol']} ({r['security_name']}) for {client_id}\n"
        f"Quantity: {qty:g} shares\n"
        f"Purchase Date: {r['purchase_date']}\n"
        f"Purchase Price: ${purchase_price:,.2f}\n"
        f"Current Price: ${current:,.2f}\n"
        f"Invested: ${invested:,.2f}\n"
        f"Current Value: ${current_value:,.2f}\n"
        f"Unrealised Gain/Loss: ${gain:,.2f} ({gain_pct:+.2f}%)"
    )


@tool
def get_portfolio_performance(client_id: str) -> str:
    """Compute the current value and return-since-purchase for every holding in a
    client's portfolio, ranked by percentage return. Use for questions like
    'Which of my holdings is my best/worst performer?' or 'How is my portfolio doing?'."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."

    rows = []
    total_invested = 0.0
    total_current = 0.0
    for _, r in client_df.iterrows():
        qty = float(r["quantity"])
        pp = float(r["purchase_price"])
        invested = qty * pp
        total_invested += invested

        if r["symbol"] == "CASH":
            total_current += invested
            continue

        current = _current_price(r["symbol"])
        if current is None:
            total_current += invested
            rows.append((r["symbol"], r["security_name"], None, invested, None))
            continue

        current_value = qty * current
        total_current += current_value
        gain_pct = (current_value - invested) / invested * 100 if invested else 0.0
        rows.append((r["symbol"], r["security_name"], gain_pct, invested, current_value))

    rows_with_data = [x for x in rows if x[2] is not None]
    rows_with_data.sort(key=lambda x: x[2], reverse=True)

    total_gain = total_current - total_invested
    total_gain_pct = (total_gain / total_invested * 100) if total_invested else 0.0

    lines = [
        f"Portfolio Performance for {client_id}",
        f"Total Invested: ${total_invested:,.2f}",
        f"Current Value: ${total_current:,.2f}",
        f"Total Return: ${total_gain:,.2f} ({total_gain_pct:+.2f}%)",
        "",
        "Holdings ranked by return since purchase:",
    ]
    for sym, name, gain_pct, invested, current_value in rows_with_data:
        lines.append(
            f"- {sym} ({name}): {gain_pct:+.2f}%  "
            f"(${invested:,.0f} → ${current_value:,.0f})"
        )

    missing = [x for x in rows if x[2] is None]
    if missing:
        lines.append("")
        lines.append("No live price available for: " + ", ".join(m[0] for m in missing))

    return "\n".join(lines)


@tool
def get_ytd_performance(client_id: str) -> str:
    """Compute the year-to-date (YTD) return for each holding in a client's portfolio,
    ranked best to worst. Use for questions like 'Which of my holdings has the best
    year-to-date return?'."""
    df = _load_data()
    client_df = df[df["client_id"] == client_id].copy()
    if client_df.empty:
        return f"No portfolio data found for client {client_id}."

    results = []
    for _, r in client_df.iterrows():
        if r["symbol"] == "CASH":
            continue
        try:
            ticker = yf.Ticker(_yf_symbol(r["symbol"]))
            hist = ticker.history(period="ytd")
            if hist.empty or len(hist) < 2:
                continue
            start = float(hist["Close"].iloc[0])
            end = float(hist["Close"].iloc[-1])
            ytd_pct = (end - start) / start * 100 if start else 0.0
            results.append((r["symbol"], r["security_name"], ytd_pct, start, end))
        except Exception:
            continue

    if not results:
        return f"Could not compute YTD returns for {client_id}'s holdings (no price data available)."

    results.sort(key=lambda x: x[2], reverse=True)

    lines = [f"Year-to-Date (YTD) Returns for {client_id} — ranked best to worst:", ""]
    for sym, name, ytd_pct, start, end in results:
        lines.append(f"- {sym} ({name}): {ytd_pct:+.2f}%  (${start:,.2f} → ${end:,.2f})")

    best = results[0]
    worst = results[-1]
    lines.append("")
    lines.append(f"Best YTD performer: {best[0]} ({best[2]:+.2f}%)")
    lines.append(f"Worst YTD performer: {worst[0]} ({worst[2]:+.2f}%)")
    return "\n".join(lines)
