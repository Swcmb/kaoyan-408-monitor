"""爬虫模块 - 轻量级抓取页面并提取正文文本"""

import time
import logging
from typing import Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# 需要移除的标签(导航、脚本、样式等噪音)
_NOISE_TAGS = ["script", "style", "nav", "footer", "header", "iframe", "noscript"]


def fetch(url: str, timeout: int = 10, retry: int = 1,
          user_agent: str = "", delay: float = 0.0) -> Optional[str]:
    """抓取URL并返回HTML文本

    :param url: 目标URL
    :param timeout: 超时秒数
    :param retry: 失败重试次数
    :param user_agent: User-Agent字符串
    :param delay: 请求前延迟(秒),用于反爬
    :return: HTML文本,失败返回None
    """
    if delay > 0:
        time.sleep(delay)

    headers = {"User-Agent": user_agent} if user_agent else {}

    # 至少尝试1次 + retry次重试
    for attempt in range(retry + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            # 优先使用响应头声明的编码,否则尝试UTF-8
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
        except requests.RequestException as e:
            logger.warning("抓取失败 [%s] 第%d次: %s", url, attempt + 1, e)
            if attempt < retry:
                time.sleep(1)
    return None


def extract_text(html: str, css_selector: str = "") -> str:
    """从HTML中提取正文文本

    :param html: HTML字符串
    :param css_selector: CSS选择器,留空则提取整个body
    :return: 纯文本(已去除多余空白)
    """
    soup = BeautifulSoup(html, "html.parser")

    # 移除噪音标签
    for tag in soup(_NOISE_TAGS):
        tag.decompose()

    # 根据选择器定位正文区域
    if css_selector:
        nodes = soup.select(css_selector)
        text = "\n".join(n.get_text(separator="\n") for n in nodes)
    else:
        body = soup.body or soup
        text = body.get_text(separator="\n")

    # 清理多余空白行,保留有效内容
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)
