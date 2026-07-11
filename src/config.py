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
class WebhookConfig:
    """Webhook机器人配置"""
    dingtalk: dict = field(default_factory=dict)    # {"url": "", "secret": ""}
    wechat_work: dict = field(default_factory=dict)  # {"url": ""}
    telegram: dict = field(default_factory=dict)     # {"bot_token": "", "chat_id": ""}


@dataclass
class Config:
    """全局配置"""
    keywords: List[str] = field(default_factory=list)
    universities: List[University] = field(default_factory=list)
    email: EmailConfig = field(default_factory=EmailConfig)
    crawler: CrawlerConfig = field(default_factory=CrawlerConfig)
    webhooks: WebhookConfig = field(default_factory=WebhookConfig)
    db_path: str = "data/monitor.db"


def _env(name: str, default: str = "") -> str:
    """读取环境变量,便于在CI中通过Secrets覆盖配置"""
    return os.environ.get(name, default)


def load_config(config_path: str) -> Config:
    """加载YAML配置文件并返回Config对象

    环境变量(优先级高于配置文件,用于CI/Secrets注入):
      KAOYAN_SMTP_HOST / KAOYAN_SMTP_USER / KAOYAN_SMTP_PASS
      KAOYAN_SMTP_PORT / KAOYAN_NOTIFY_TO (逗号分隔多个收件人)
      KAOYAN_EMAIL_ENABLED (1/true 启用)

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

    # 解析邮件配置(支持环境变量覆盖)
    email_raw = raw.get("email", {})
    smtp_user = _env("KAOYAN_SMTP_USER", email_raw.get("smtp_user", ""))
    smtp_host = _env("KAOYAN_SMTP_HOST", email_raw.get("smtp_host", ""))
    # 当环境变量提供了凭证时,自动启用邮件
    env_enabled = _env("KAOYAN_EMAIL_ENABLED", "").lower() in ("1", "true", "yes")
    email = EmailConfig(
        enabled=bool(email_raw.get("enabled", False)) or env_enabled or bool(smtp_user),
        smtp_host=smtp_host,
        smtp_port=int(_env("KAOYAN_SMTP_PORT", str(email_raw.get("smtp_port", 465)))),
        smtp_user=smtp_user,
        smtp_pass=_env("KAOYAN_SMTP_PASS", email_raw.get("smtp_pass", "")),
        from_addr=email_raw.get("from_addr", "") or smtp_user,
        to_addrs=(
            [s for s in _env("KAOYAN_NOTIFY_TO", "").split(",") if s]
            or list(email_raw.get("to_addrs", []) or [])
        ),
    )

    # 解析爬虫配置
    crawler_raw = raw.get("crawler", {})
    crawler = CrawlerConfig(
        timeout=int(crawler_raw.get("timeout", 10)),
        retry=int(crawler_raw.get("retry", 1)),
        delay=float(crawler_raw.get("delay", 1.0)),
        user_agent=crawler_raw.get(
            "user_agent",
            "Mozilla/5.0 (compatible; KaoyanMonitor/2.0)",
        ),
    )

    # 解析webhook配置(支持环境变量覆盖)
    wh_raw = raw.get("webhooks", {}) or {}
    ding_url = _env("KAOYAN_DINGTALK_URL", wh_raw.get("dingtalk", {}).get("url", ""))
    wechat_url = _env("KAOYAN_WECHAT_URL", wh_raw.get("wechat_work", {}).get("url", ""))
    tg_token = _env("KAOYAN_TG_TOKEN", wh_raw.get("telegram", {}).get("bot_token", ""))
    tg_chat = _env("KAOYAN_TG_CHAT", wh_raw.get("telegram", {}).get("chat_id", ""))
    webhooks = WebhookConfig(
        dingtalk={"url": ding_url, "secret": wh_raw.get("dingtalk", {}).get("secret", "")} if ding_url else {},
        wechat_work={"url": wechat_url} if wechat_url else {},
        telegram={"bot_token": tg_token, "chat_id": tg_chat} if tg_token else {},
    )

    return Config(
        keywords=list(raw.get("keywords", [])),
        universities=universities,
        email=email,
        crawler=crawler,
        webhooks=webhooks,
    )
