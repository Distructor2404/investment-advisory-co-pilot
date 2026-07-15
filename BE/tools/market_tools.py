import yfinance as yf
from langchain_core.tools import tool


@tool
def get_stock_price(symbol: str) -> str:
    """Get the current/latest stock price and key stats for a given ticker symbol."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        price = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
        if price is None:
            hist = ticker.history(period="1d")
            if hist.empty:
                return f"Could not retrieve price data for {symbol}."
            price = hist["Close"].iloc[-1]
        name = info.get("shortName", symbol)
        market_cap = info.get("marketCap")
        pe_ratio = info.get("trailingPE")
        dividend_yield = info.get("dividendYield")
        fifty_two_high = info.get("fiftyTwoWeekHigh")
        fifty_two_low = info.get("fiftyTwoWeekLow")

        lines = [
            f"**{name}** ({symbol.upper()})",
            f"Current Price: ${price:,.2f}",
        ]
        if market_cap:
            if market_cap >= 1e12:
                lines.append(f"Market Cap: ${market_cap / 1e12:.2f}T")
            elif market_cap >= 1e9:
                lines.append(f"Market Cap: ${market_cap / 1e9:.2f}B")
            else:
                lines.append(f"Market Cap: ${market_cap / 1e6:.2f}M")
        if pe_ratio:
            lines.append(f"P/E Ratio: {pe_ratio:.2f}")
        if dividend_yield:
            lines.append(f"Dividend Yield: {dividend_yield * 100:.2f}%")
        if fifty_two_high and fifty_two_low:
            lines.append(f"52-Week Range: ${fifty_two_low:,.2f} – ${fifty_two_high:,.2f}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error fetching price for {symbol}: {e}"


@tool
def get_stock_history(symbol: str, period: str = "1mo") -> str:
    """Get historical price data for a stock. Period options: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, ytd, max."""
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period)
        if hist.empty:
            return f"No historical data found for {symbol} over period '{period}'."
        lines = [f"Historical Prices for {symbol.upper()} (period: {period}):", ""]
        sample = hist.tail(10)
        for date, row in sample.iterrows():
            date_str = date.strftime("%Y-%m-%d")
            lines.append(
                f"- {date_str}: Open ${row['Open']:.2f} | High ${row['High']:.2f} | "
                f"Low ${row['Low']:.2f} | Close ${row['Close']:.2f} | Vol {int(row['Volume']):,}"
            )
        if len(hist) > 10:
            lines.insert(2, f"(Showing last 10 of {len(hist)} trading days)\n")

        first_close = hist["Close"].iloc[0]
        last_close = hist["Close"].iloc[-1]
        change_pct = (last_close - first_close) / first_close * 100
        lines.append(f"\nPeriod Return: {change_pct:+.2f}%")
        return "\n".join(lines)
    except Exception as e:
        return f"Error fetching history for {symbol}: {e}"


@tool
def get_technical_indicators(symbol: str) -> str:
    """Calculate technical indicators (SMA-20, SMA-50, SMA-200, EMA-12, EMA-26, RSI-14) for a given stock symbol."""
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1y")
        if hist.empty or len(hist) < 26:
            return f"Insufficient data to compute technical indicators for {symbol}."

        close = hist["Close"]
        sma_20 = close.rolling(window=20).mean().iloc[-1]
        sma_50 = close.rolling(window=50).mean().iloc[-1] if len(close) >= 50 else None
        sma_200 = close.rolling(window=200).mean().iloc[-1] if len(close) >= 200 else None
        ema_12 = close.ewm(span=12, adjust=False).mean().iloc[-1]
        ema_26 = close.ewm(span=26, adjust=False).mean().iloc[-1]

        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = (100 - (100 / (1 + rs))).iloc[-1]

        current = close.iloc[-1]
        lines = [
            f"Technical Indicators for {symbol.upper()} (Current: ${current:.2f}):",
            "",
            f"- SMA-20:  ${sma_20:.2f}",
        ]
        if sma_50:
            lines.append(f"- SMA-50:  ${sma_50:.2f}")
        if sma_200:
            lines.append(f"- SMA-200: ${sma_200:.2f}")
        lines.extend([
            f"- EMA-12:  ${ema_12:.2f}",
            f"- EMA-26:  ${ema_26:.2f}",
            f"- RSI-14:  {rsi:.1f}",
            "",
        ])

        if rsi > 70:
            lines.append("RSI Signal: **Overbought** (RSI > 70)")
        elif rsi < 30:
            lines.append("RSI Signal: **Oversold** (RSI < 30)")
        else:
            lines.append("RSI Signal: Neutral")

        if sma_50 and current > sma_50:
            lines.append("Trend: Price is **above** SMA-50 (bullish)")
        elif sma_50:
            lines.append("Trend: Price is **below** SMA-50 (bearish)")
        return "\n".join(lines)
    except Exception as e:
        return f"Error computing technical indicators for {symbol}: {e}"


