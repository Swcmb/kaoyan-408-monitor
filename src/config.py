"""配置加载模块 - 读取YAML配置并返回结构化对象"""

import os
from dataclasses import dataclass, field
from typing import List

import yaml


@dataclass
class University:
    """单个院校监控配置"""
    name: str
    url: str
    css_selector: str = ""


@dataclass
class EmailConfig:
    """邮件通知配置"""
    enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_pass: str = ""
    from_addr: str = ""
    to_addrs: List[str] = field(default_factory=list)


@dataclass
class CrawlerConfig:
    """爬虫运行参数"""
    timeout: int = 10
    retry: int = 1
    delay: float = 1.0
    user_agent: str = "Mozilla/5.0 (compatible; KaoyanMonitor/1.0)"


@dataclass
class Config:
    """全局配置"""
    keywords: List[str] = field(default_factory=list)
    universities: List[University] = field(default_factory=list)
    email: EmailConfig = field(default_factory=EmailConfig)
    crawler: CrawlerConfig = field(default_factory=CrawlerConfig)
    db_path: str = "data/monitor.db"


def load_config(config_path: str) -> Config:
    """加载YAML配置文件并返回Config对象

    :param config_path: 配置文件路径
    :return: Config对象
    :raises FileNotFoundError: 配置文件不存在
    :raises yaml.YAMLError: 配置文件格式错误
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    # 解析院校列表
    universities = [
        University(
            name=u.get("name", ""),
            url=u.get("url", ""),
            css_selector=u.get("css_selector", ""),
        )
        for u in raw.get("universities", [])
    ]

    # 解析邮件配置
    email_raw = raw.get("email", {})
    email = EmailConfig(
        enabled=bool(email_raw.get("enabled", False)),
        smtp_host=email_raw.get("smtp_host", ""),
        smtp_port=int(email_raw.get("smtp_port", 465)),
        smtp_user=email_raw.get("smtp_user", ""),
        smtp_pass=email_raw.get("smtp_pass", ""),
        from_addr=email_raw.get("from_addr", ""),
        to_addrs=list(email_raw.get("to_addrs", []) or []),
    )

    # 解析爬虫配置
    crawler_raw = raw.get("crawler", {})
    crawler = CrawlerConfig(
        timeout=int(crawler_raw.get("timeout", 10)),
        retry=int(crawler_raw.get("retry", 1)),
        delay=float(crawler_raw.get("delay", 1.0)),
        user_agent=crawler_raw.get(
            "user_agent",
            "Mozilla/5.0 (compatible; KaoyanMonitor/1.0)",
        ),
    )

    return Config(
        keywords=list(raw.get("keywords", [])),
        universities=universities,
        email=email,
        crawler=crawler,
    )
