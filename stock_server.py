import json
import os
from typing import Any
import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

# 初始化 MCP 服务器
mcp = FastMCP("StockServer")

ALPHA_VANTAGE_BASE = "https://www.alphavantage.co/query"
API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY")  # 从环境变量中读取API_KEY
USER_AGENT = "stock-app/1.0"

async def fetch_stock_quote(symbol: str) -> dict[str, Any] | None:
    """
    从 Alpha Vantage API 获取股票实时报价。
    :param symbol: 股票代码（如 AAPL, TSLA）
    :return: 股票数据字典；若出错返回包含 error 信息的字典
    """
    params = {
        "function": "GLOBAL_QUOTE",
        "symbol": symbol.upper(),
        "apikey": API_KEY
    }
    headers = {"User-Agent": USER_AGENT}
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                ALPHA_VANTAGE_BASE,
                params=params,
                headers=headers,
                timeout=30.0
            )
            response.raise_for_status()
            res = response.json()
            
            # Alpha Vantage 错误检查
            if "Error Message" in res:
                return {"error": f"股票代码错误: {res['Error Message']}"}
            if "Note" in res:
                return {"error": "API调用频率超限，请稍后再试"}
                
            return res
        except httpx.HTTPStatusError as e:
            return {"error": f"HTTP 错误: {e.response.status_code}"}
        except Exception as e:
            return {"error": f"请求失败: {str(e)}"}

async def fetch_company_overview(symbol: str) -> dict[str, Any] | None:
    """
    获取公司基本信息。
    :param symbol: 股票代码
    :return: 公司信息字典
    """
    params = {
        "function": "OVERVIEW",
        "symbol": symbol.upper(),
        "apikey": API_KEY
    }
    headers = {"User-Agent": USER_AGENT}
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                ALPHA_VANTAGE_BASE,
                params=params,
                headers=headers,
                timeout=30.0
            )
            response.raise_for_status()
            res = response.json()
            
            if "Error Message" in res:
                return {"error": f"股票代码错误: {res['Error Message']}"}
            if "Note" in res:
                return {"error": "API调用频率超限，请稍后再试"}
                
            return res
        except Exception as e:
            return {"error": f"请求失败: {str(e)}"}

def format_stock_quote(data: dict[str, Any] | str) -> str:
    """
    将股票报价数据格式化为易读文本。
    :param data: 股票数据（可以是字典或 JSON 字符串）
    :return: 格式化后的股票信息字符串
    """
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception as e:
            return f"无法解析股票数据: {e}"
    
    if "error" in data:
        return f"⚠️ {data['error']}"
    
    # Alpha Vantage GLOBAL_QUOTE 数据结构
    quote = data.get("Global Quote", {})
    if not quote:
        return "❌ 未找到股票数据"
    
    symbol = quote.get("01. symbol", "N/A")
    price = quote.get("05. price", "N/A")
    change = quote.get("09. change", "N/A") 
    change_percent = quote.get("10. change percent", "N/A")
    volume = quote.get("06. volume", "N/A")
    latest_day = quote.get("07. latest trading day", "N/A")
    
    # 格式化变化百分比
    if change_percent != "N/A":
        change_percent = change_percent.rstrip('%')
    
    # 判断涨跌emoji
    change_emoji = "📈" if change != "N/A" and float(change) >= 0 else "📉"
    
    return (
        f"📊 {symbol} 股票信息\n"
        f"💰 当前价格: ${price}\n"
        f"{change_emoji} 涨跌: ${change} ({change_percent}%)\n"
        f"📦 成交量: {volume}\n" 
        f"📅 交易日: {latest_day}\n"
    )

def format_company_info(data: dict[str, Any] | str) -> str:
    """
    格式化公司基本信息。
    """
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception as e:
            return f"无法解析公司数据: {e}"
    
    if "error" in data:
        return f"⚠️ {data['error']}"
    
    if not data or data.get("Symbol") is None:
        return "❌ 未找到公司信息"
    
    symbol = data.get("Symbol", "N/A")
    name = data.get("Name", "N/A") 
    sector = data.get("Sector", "N/A")
    industry = data.get("Industry", "N/A")
    market_cap = data.get("MarketCapitalization", "N/A")
    pe_ratio = data.get("PERatio", "N/A")
    description = data.get("Description", "")[:200] + "..." if data.get("Description") else "N/A"
    
    return (
        f"🏢 {name} ({symbol})\n"
        f"🏭 行业: {sector} - {industry}\n"
        f"💎 市值: ${market_cap}\n" 
        f"📊 P/E比率: {pe_ratio}\n"
        f"📝 简介: {description}\n"
    )

@mcp.tool()
async def get_stock_price(symbol: str) -> str:
    """
    获取指定股票的实时价格和基本交易信息。
    :param symbol: 股票代码（如 AAPL, TSLA, MSFT）
    :return: 格式化的股票价格信息
    """
    data = await fetch_stock_quote(symbol)
    return format_stock_quote(data)

@mcp.tool()
async def get_company_info(symbol: str) -> str:
    """
    获取指定股票对应公司的基本信息。
    :param symbol: 股票代码（如 AAPL, TSLA, MSFT）
    :return: 格式化的公司信息
    """
    data = await fetch_company_overview(symbol)
    return format_company_info(data)

@mcp.tool()
async def search_stock_symbol(keywords: str) -> str:
    """
    根据公司名称或关键词搜索对应的股票代码。
    :param keywords: 公司名称或关键词（如 Apple, Tesla）
    :return: 匹配的股票代码列表
    """
    params = {
        "function": "SYMBOL_SEARCH",
        "keywords": keywords,
        "apikey": API_KEY
    }
    headers = {"User-Agent": USER_AGENT}
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                ALPHA_VANTAGE_BASE,
                params=params,
                headers=headers,
                timeout=30.0
            )
            response.raise_for_status()
            res = response.json()
            
            if "Error Message" in res:
                return f"⚠️ 搜索错误: {res['Error Message']}"
            if "Note" in res:
                return "⚠️ API调用频率超限，请稍后再试"
            
            matches = res.get("bestMatches", [])
            if not matches:
                return f"❌ 未找到与 '{keywords}' 相关的股票"
            
            result = f"🔍 '{keywords}' 的搜索结果:\n\n"
            for i, match in enumerate(matches[:5], 1):  # 只显示前5个结果
                symbol = match.get("1. symbol", "N/A")
                name = match.get("2. name", "N/A") 
                type_info = match.get("3. type", "N/A")
                region = match.get("4. region", "N/A")
                
                result += f"{i}. {symbol} - {name}\n   类型: {type_info} | 地区: {region}\n\n"
            
            return result
            
        except Exception as e:
            return f"⚠️ 搜索失败: {str(e)}"

if __name__ == "__main__":
    # 检查API密钥
    if not API_KEY:
        print("❌ 错误: 请设置 ALPHA_VANTAGE_API_KEY 环境变量")
        print("🔗 获取免费API密钥: https://www.alphavantage.co/support/#api-key")
        exit(1)
    
    
    
    # 以标准 stdio 方式运行 MCP 服务器
    mcp.run(transport='stdio')
   