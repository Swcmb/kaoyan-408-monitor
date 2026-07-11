"""主程序入口 - 编排配置、爬取、检测,JSON存储哈希"""

import os
import sys
import json
import argparse
import logging
from typing import List, Dict

# 支持作为模块或脚本运行
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src import config as config_mod
    from src import crawler, comparator
else:
    from . import config as config_mod
    from . import crawler, comparator

from src.comparator import ChangeResult


def setup_logging(verbose: bool = False):
    """配置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_hashes(path: str) -> Dict[str, str]:
    """加载历史哈希映射 {url: hash}

    :param path: JSON文件路径
    :return: 哈希字典,文件不存在返回空字典
    """
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        logging.warning("哈希文件读取失败,视为空: %s", path)
        return {}


def save_hashes(path: str, hashes: Dict[str, str]) -> None:
    """保存哈希映射到JSON文件

    :param path: JSON文件路径
    :param hashes: 哈希字典
    """
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hashes, f, ensure_ascii=False, indent=2)


def run_once(config_path: str) -> List[ChangeResult]:
    """执行一次完整监控流程

    :param config_path: 配置文件路径
    :return: 变更检测结果列表
    """
    cfg = config_mod.load_config(config_path)
    hashes = load_hashes(cfg.hashes_path)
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
            results.append(ChangeResult(
                university=uni.name, url=uni.url,
                is_changed=False, is_new=False, error="抓取失败",
            ))
            logging.warning("抓取失败: %s", uni.name)
            continue

        text = crawler.extract_text(html, uni.css_selector)
        old_hash = hashes.get(uni.url, "")
        result = comparator.compare(
            university=uni.name,
            url=uni.url,
            new_text=text,
            old_hash=old_hash,
            keywords=cfg.keywords,
        )
        results.append(result)

        # 更新哈希映射
        hashes[uni.url] = result.new_hash

        if result.is_changed:
            logging.warning("检测到变更: %s", uni.name)
        elif result.is_new:
            logging.info("首次监控: %s", uni.name)

    # 保存最新哈希
    save_hashes(cfg.hashes_path, hashes)

    # 直接输出结果到控制台
    print(format_output(results))

    return results


def format_output(results: List[ChangeResult]) -> str:
    """格式化控制台输出

    :param results: 检测结果列表
    :return: 格式化文本
    """
    if not results:
        return "本次无监控结果。"

    lines = ["=" * 60, "考研院校改考监控报告", "=" * 60]
    changed = [r for r in results if r.is_changed]
    new = [r for r in results if r.is_new]
    failed = [r for r in results if r.error]
    unchanged = [r for r in results
                 if not r.is_changed and not r.is_new and not r.error]

    if changed:
        lines.append("\n【变更告警】共 %d 项" % len(changed))
        for r in changed:
            kws = ", ".join(r.keyword_hits) or "无"
            lines.append("  - %s" % r.university)
            lines.append("    URL: %s" % r.url)
            lines.append("    命中关键词: %s" % kws)

    if new:
        lines.append("\n【首次监控】共 %d 项" % len(new))
        for r in new:
            kws = ", ".join(r.keyword_hits) or "无"
            lines.append("  - %s (%s)" % (r.university, r.url))
            lines.append("    命中关键词: %s" % kws)

    if failed:
        lines.append("\n【抓取失败】共 %d 项" % len(failed))
        for r in failed:
            lines.append("  - %s: %s" % (r.university, r.error))

    if unchanged:
        lines.append("\n【无变化】共 %d 项" % len(unchanged))

    lines.append("\n" + "=" * 60)
    return "\n".join(lines)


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
        "-v", "--verbose",
        action="store_true",
        help="启用详细日志",
    )
    args = parser.parse_args()

    setup_logging(args.verbose)

    # 切换到项目根目录,保证相对路径生效
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.chdir(project_root)

    results = run_once(config_path=args.config)

    # 全部失败时返回非零退出码
    failed_count = sum(1 for r in results if r.error)
    if failed_count == len(results) and results:
        sys.exit(1)


if __name__ == "__main__":
    main()
