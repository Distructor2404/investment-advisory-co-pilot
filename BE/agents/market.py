from tools.market_tools import (
    get_stock_price,
    get_stock_history,
)
from tools.news_tools import search_news, search_stock_news

MARKET_TOOLS = [
    get_stock_price,
    get_stock_history,
    search_stock_news,
    search_news,
]
