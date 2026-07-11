"""静态报告生成模块 - 生成HTML仪表盘,无需Web服务器"""

import os
import html
import logging
from datetime import datetime
from typing import List

from .comparator import ChangeResult
from .storage import Storage

logger = logging.getLogger(__name__)


def _esc(text: str) -> str:
    """HTML转义,防止XSS"""
    return html.escape(text or "", quote=True)


def generate_report(results: List[ChangeResult], store: Storage,
                    output_path: str = "data/report.html") -> str:
    """生成静态HTML监控报告

    :param results: 本次变更检测结果
    :param store: 存储实例(用于查询历史)
    :param output_path: HTML输出路径
    :return: 生成的HTML文件路径
    """
    # 统计数据
    total = len(results)
    changed = [r for r in results if r.is_changed]
    new = [r for r in results if r.is_new]
    failed = [r for r in results if r.error]
    unchanged = total - len(changed) - len(new) - len(failed)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 构建HTML
    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="zh-CN"><head>')
    parts.append('<meta charset="UTF-8">')
    parts.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    parts.append("<title>考研改考监控仪表盘</title>")
    parts.append("<style>")
    parts.append(_CSS)
    parts.append("</style></head><body>")
    parts.append('<div class="container">')

    # 头部
    parts.append('<header><h1>考研院校改考监控仪表盘</h1>')
    parts.append('<p class="meta">报告生成时间: %s</p></header>' % _esc(now))

    # 概览卡片
    parts.append('<section class="cards">')
    parts.append(_card("监控院校", total, ""))
    parts.append(_card("检测到变更", len(changed), "danger"))
    parts.append(_card("首次监控", len(new), "info"))
    parts.append(_card("抓取失败", len(failed), "warning"))
    parts.append(_card("无变化", unchanged, "success"))
    parts.append("</section>")

    # 变更告警列表
    if changed:
        parts.append('<section><h2 class="danger">变更告警</h2><ul class="list">')
        for r in changed:
            kws = ", ".join(r.keyword_hits) or "无"
            parts.append(
                '<li class="item danger"><div class="title">%s</div>'
                '<div class="url"><a href="%s" target="_blank">%s</a></div>'
                '<div class="kws">命中关键词: %s</div>'
                '<div class="hash">新哈希: %s</div></li>'
                % (_esc(r.university), _esc(r.url), _esc(r.url),
                   _esc(kws), _esc(r.new_hash[:16]))
            )
        parts.append("</ul></section>")

    # 首次监控列表
    if new:
        parts.append('<section><h2 class="info">首次监控</h2><ul class="list">')
        for r in new:
            kws = ", ".join(r.keyword_hits) or "无"
            parts.append(
                '<li class="item info"><div class="title">%s</div>'
                '<div class="kws">命中关键词: %s</div></li>'
                % (_esc(r.university), _esc(kws))
            )
        parts.append("</ul></section>")

    # 失败列表
    if failed:
        parts.append('<section><h2 class="warning">抓取失败</h2><ul class="list">')
        for r in failed:
            parts.append(
                '<li class="item warning"><div class="title">%s</div>'
                '<div class="err">%s</div></li>'
                % (_esc(r.university), _esc(r.error))
            )
        parts.append("</ul></section>")

    # 历史快照表格(取所有院校最近3条)
    parts.append('<section><h2>最近历史快照</h2>')
    parts.append('<table class="history"><thead><tr>'
                 '<th>院校</th><th>抓取时间</th><th>哈希(前8位)</th>'
                 '</tr></thead><tbody>')
    seen_urls = set()
    for r in results:
        if r.url in seen_urls or r.error:
            continue
        seen_urls.add(r.url)
        history = store.get_history(r.url, limit=3)
        for h in history:
            parts.append(
                "<tr><td>%s</td><td>%s</td><td><code>%s</code></td></tr>"
                % (_esc(h.get("university_name", "")),
                   _esc(h.get("fetched_at", "")),
                   _esc(h.get("content_hash", "")[:8]))
            )
    parts.append("</tbody></table></section>")

    parts.append('<footer><p>由 考研院校改考提醒工具 自动生成 | '
                 '<a href="https://github.com/Swcmb/kaoyan-monitor">GitHub</a>'
                 '</p></footer>')
    parts.append("</div></body></html>")

    html_content = "\n".join(parts)

    # 写入文件
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    logger.info("报告已生成: %s", output_path)
    return output_path


def _card(title: str, value: int, css_class: str) -> str:
    """生成统计卡片HTML"""
    return (
        '<div class="card %s"><div class="value">%d</div>'
        '<div class="title">%s</div></div>'
        % (css_class, value, _esc(title))
    )


_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, "Segoe UI", Roboto, sans-serif;
       background: #f5f7fa; color: #2c3e50; line-height: 1.6; }
.container { max-width: 960px; margin: 0 auto; padding: 20px; }
header { text-align: center; margin-bottom: 30px; }
header h1 { color: #2c3e50; font-size: 1.8em; }
.meta { color: #7f8c8d; font-size: 0.9em; }
.cards { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 30px; }
.card { flex: 1; min-width: 140px; background: #fff; border-radius: 8px;
        padding: 18px; text-align: center; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
.card .value { font-size: 2em; font-weight: bold; }
.card .title { color: #7f8c8d; font-size: 0.85em; margin-top: 4px; }
.card.danger .value { color: #c0392b; }
.card.info .value { color: #2980b9; }
.card.warning .value { color: #f39c12; }
.card.success .value { color: #27ae60; }
section { background: #fff; border-radius: 8px; padding: 20px;
          margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }
h2 { border-bottom: 2px solid #ecf0f1; padding-bottom: 8px; margin-bottom: 12px; }
h2.danger { color: #c0392b; }
h2.info { color: #2980b9; }
h2.warning { color: #f39c12; }
.list { list-style: none; }
.item { padding: 12px; border-left: 3px solid #bdc3c7; margin-bottom: 8px;
        background: #fafbfc; border-radius: 4px; }
.item.danger { border-left-color: #c0392b; }
.item.info { border-left-color: #2980b9; }
.item.warning { border-left-color: #f39c12; }
.item .title { font-weight: bold; }
.item .url a { color: #3498db; font-size: 0.85em; word-break: break-all; }
.item .kws { color: #7f8c8d; font-size: 0.9em; margin-top: 4px; }
.item .hash { color: #95a5a6; font-size: 0.8em; margin-top: 2px; }
.item .err { color: #c0392b; font-size: 0.85em; }
.history { width: 100%; border-collapse: collapse; font-size: 0.9em; }
.history th, .history td { padding: 8px 12px; text-align: left;
                          border-bottom: 1px solid #ecf0f1; }
.history th { color: #7f8c8d; font-weight: 600; }
.history code { font-family: monospace; color: #34495e; }
footer { text-align: center; color: #95a5a6; font-size: 0.85em; padding: 20px; }
footer a { color: #3498db; }
"""
