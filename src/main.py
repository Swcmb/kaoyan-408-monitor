"""主程序入口 - 编排配置、爬取、检测、通知、存储"""

import os
import sys
import argparse
import logging
from logging.handlers import RotatingFileHandler
from typing import List

# 支持作为模块或脚本运行
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src import config as config_mod
    from src import crawler, comparator, storage, notifier, reporter, differ, webhook
else:
    from . import config as config_mod
    from . import crawler, comparator, storage, notifier, reporter, differ, webhook

from src.comparator import ChangeResult


def setup_logging(verbose: bool = False, log_file: str = ""):
    """配置日志(控制台 + 可选文件轮转)

    :param verbose: 是否启用DEBUG级别
    :param log_file: 日志文件路径,留空则仅输出控制台
    """
    level = logging.DEBUG if verbose else logging.INFO
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    root = logging.getLogger()
    root.setLevel(level)
    # 清理已有handler,避免重复
    root.handlers.clear()

    # 控制台handler
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    # 文件handler(轮转,单文件1MB,保留3份)
    if log_file:
        os.makedirs(os.path.dirname(log_file) or ".", exist_ok=True)
        file_h = RotatingFileHandler(
            log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8",
        )
        file_h.setFormatter(fmt)
        root.addHandler(file_h)


def run_once(config_path: str, db_path: str = "",
             force_email: bool = False) -> List[ChangeResult]:
    """执行一次完整监控流程

    :param config_path: 配置文件路径
    :param db_path: 数据库路径(覆盖配置)
    :param force_email: 是否强制发送邮件
    :return: 变更检测结果列表
    """
    cfg = config_mod.load_config(config_path)
    db = storage.Storage(db_path or cfg.db_path)
    results: List[ChangeResult] = []

    for uni in cfg.universities:
        logging.info("正在监控: %s (%s)", uni.name, uni.url)

        html = crawler.fetch(
            url=uni.url,
            timeout=cfg.crawler.timeout,
            retry=cfg.crawler.retry,
            user_agent=cfg.crawler.user_agent,
            delay=cfg.crawler.delay,
        )

        if html is None:
            result = ChangeResult(
                university=uni.name,
                url=uni.url,
                is_changed=False,
                is_new=False,
                error="抓取失败",
            )
            results.append(result)
            logging.warning("抓取失败: %s", uni.name)
            continue

        text = crawler.extract_text(html, uni.css_selector)
        old_hash = db.get_last_hash(uni.url)
        old_content = db.get_last_content(uni.url) if old_hash else ""
        result = comparator.compare(
            university=uni.name,
            url=uni.url,
            new_text=text,
            old_hash=old_hash or "",
            keywords=cfg.keywords,
        )

        # 变更时计算差分摘要
        if result.is_changed and old_content:
            _, added_lines = differ.compute_diff(old_content, text)
            result.diff_summary = differ.summarize_changes(added_lines)
            logging.info("变更摘要:\n%s", result.diff_summary)

        results.append(result)

        # 保存快照
        db.save_snapshot(
            url=uni.url,
            university_name=uni.name,
            content_hash=result.new_hash,
            content=text,
        )

        if result.is_changed:
            logging.warning("检测到变更: %s", uni.name)
        elif result.is_new:
            logging.info("首次监控: %s", uni.name)

    # 输出报告
    report = notifier.format_console(results)
    print(report)

    # 生成静态HTML仪表盘
    try:
        report_path = reporter.generate_report(results, db)
        logging.info("HTML报告已生成: %s", report_path)
    except Exception as e:
        logging.error("报告生成失败: %s", e)

    # 发送邮件
    if force_email or cfg.email.enabled:
        notifier.send_email(cfg.email, results)

    # 发送Webhook通知(钉钉/企业微信/Telegram)
    wh = cfg.webhooks
    if wh.dingtalk or wh.wechat_work or wh.telegram:
        webhook.notify_webhooks(
            {
                "dingtalk": wh.dingtalk,
                "wechat_work": wh.wechat_work,
                "telegram": wh.telegram,
            },
            results,
        )

    return results


def main():
    """CLI入口"""
    parser = argparse.ArgumentParser(
        description="考研院校改考提醒工具 - 监控招生简章变动",
    )
    parser.add_argument(
        "-c", "--config",
        default="config/config.yaml",
        help="配置文件路径(默认: config/config.yaml)",
    )
    parser.add_argument(
        "-d", "--db",
        default="",
        help="SQLite数据库路径(默认使用配置)",
    )
    parser.add_argument(
        "--notify-email",
        action="store_true",
        help="强制发送邮件通知(即使配置未启用)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="启用详细日志",
    )
    parser.add_argument(
        "--log-file",
        default="logs/kaoyan.log",
        help="日志文件路径(默认: logs/kaoyan.log,留空则仅控制台)",
    )
    args = parser.parse_args()

    setup_logging(args.verbose, args.log_file)

    # 切换到项目根目录,保证相对路径生效
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(project_root)

    results = run_once(
        config_path=args.config,
        db_path=args.db,
        force_email=args.notify_email,
    )

    # 退出码:有变更返回0(正常),全部失败返回1
    failed_count = sum(1 for r in results if r.error)
    if failed_count == len(results) and results:
        sys.exit(1)


if __name__ == "__main__":
    main()
