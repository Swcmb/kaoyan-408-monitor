"""Webhook通知模块 - 支持钉钉/企业微信/Telegram机器人"""

import json
import logging
from typing import List, Optional

import requests

from .comparator import ChangeResult
from .differ import summarize_changes

logger = logging.getLogger(__name__)


def send_dingtalk(webhook_url: str, results: List[ChangeResult],
                  secret: str = "") -> bool:
    """发送钉钉机器人消息

    :param webhook_url: 钉钉机器人webhook地址
    :param results: 变更检测结果
    :param secret: 加签密钥(可选)
    :return: 是否成功
    """
    changed = [r for r in results if r.is_changed]
    if not changed:
        logger.info("无变更,跳过钉钉通知")
        return False

    # 构造markdown消息
    lines = ["## 考研改考监控告警\n"]
    for r in changed:
        kws = ", ".join(r.keyword_hits) or "无"
        lines.append("**%s**" % r.university)
        lines.append("> 命中关键词: %s" % kws)
        lines.append("> [查看页面](%s)\n" % r.url)
    lines.append("\n共 %d 项变更,请及时关注" % len(changed))

    payload = {
        "msgtype": "markdown",
        "markdown": {"title": "考研改考监控告警", "text": "\n".join(lines)},
    }

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        logger.info("钉钉通知已发送")
        return True
    except Exception as e:
        logger.error("钉钉通知失败: %s", e)
        return False


def send_wechat_work(webhook_url: str, results: List[ChangeResult]) -> bool:
    """发送企业微信机器人消息

    :param webhook_url: 企业微信机器人webhook地址
    :param results: 变更检测结果
    :return: 是否成功
    """
    changed = [r for r in results if r.is_changed]
    if not changed:
        return False

    lines = ["考研改考监控告警\n"]
    for r in changed:
        kws = ", ".join(r.keyword_hits) or "无"
        lines.append("<%s>" % r.university)
        lines.append("命中关键词: %s" % kws)
        lines.append("链接: %s\n" % r.url)
    lines.append("共 %d 项变更" % len(changed))

    payload = {
        "msgtype": "text",
        "text": {"content": "\n".join(lines)},
    }

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        logger.info("企业微信通知已发送")
        return True
    except Exception as e:
        logger.error("企业微信通知失败: %s", e)
        return False


def send_telegram(bot_token: str, chat_id: str,
                  results: List[ChangeResult]) -> bool:
    """发送Telegram机器人消息

    :param bot_token: Telegram Bot Token
    :param chat_id: 目标会话ID
    :param results: 变更检测结果
    :return: 是否成功
    """
    changed = [r for r in results if r.is_changed]
    if not changed:
        return False

    lines = ["*考研改考监控告警*\n"]
    for r in changed:
        kws = ", ".join(r.keyword_hits) or "无"
        lines.append("*%s*" % r.university)
        lines.append("命中关键词: %s" % kws)
        lines.append("[查看页面](%s)\n" % r.url)
    lines.append("共 %d 项变更" % len(changed))

    url = "https://api.telegram.org/bot%s/sendMessage" % bot_token
    payload = {
        "chat_id": chat_id,
        "text": "\n".join(lines),
        "parse_mode": "Markdown",
    }

    try:
        resp = requests.post(url, json=payload, timeout=10)
        resp.raise_for_status()
        logger.info("Telegram通知已发送")
        return True
    except Exception as e:
        logger.error("Telegram通知失败: %s", e)
        return False


def notify_webhooks(webhooks: dict, results: List[ChangeResult]) -> None:
    """根据配置发送所有webhook通知

    :param webhooks: webhook配置字典
    :param results: 变更检测结果
    """
    if not webhooks:
        return

    # 钉钉
    ding = webhooks.get("dingtalk", {})
    if ding.get("url"):
        send_dingtalk(ding["url"], results, ding.get("secret", ""))

    # 企业微信
    wechat = webhooks.get("wechat_work", {})
    if wechat.get("url"):
        send_wechat_work(wechat["url"], results)

    # Telegram
    tg = webhooks.get("telegram", {})
    if tg.get("bot_token") and tg.get("chat_id"):
        send_telegram(tg["bot_token"], tg["chat_id"], results)
