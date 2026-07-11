"""通知模块 - 控制台输出与可选邮件通知"""

import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List

from .comparator import ChangeResult
from .config import EmailConfig

logger = logging.getLogger(__name__)


def format_console(results: List[ChangeResult]) -> str:
    """格式化控制台输出表格

    :param results: 变更检测结果列表
    :return: 格式化文本
    """
    if not results:
        return "本次无监控结果。"

    lines = []
    lines.append("=" * 70)
    lines.append("考研院校改考监控报告")
    lines.append("=" * 70)

    changed = [r for r in results if r.is_changed]
    new = [r for r in results if r.is_new]
    failed = [r for r in results if r.error]
    unchanged = [r for r in results
                 if not r.is_changed and not r.is_new and not r.error]

    if changed:
        lines.append("\n【变更告警】共 %d 项" % len(changed))
        for r in changed:
            lines.append("  - %s" % r.university)
            lines.append("    URL: %s" % r.url)
            lines.append("    命中关键词: %s"
                         % (", ".join(r.keyword_hits) or "无"))
            lines.append("    新哈希: %s" % r.new_hash[:16])
            if r.diff_summary:
                lines.append("    变更摘要:")
                for dl in r.diff_summary.splitlines()[:5]:
                    lines.append("      %s" % dl)

    if new:
        lines.append("\n【首次监控】共 %d 项" % len(new))
        for r in new:
            lines.append("  - %s (%s)" % (r.university, r.url))
            lines.append("    命中关键词: %s"
                         % (", ".join(r.keyword_hits) or "无"))

    if failed:
        lines.append("\n【抓取失败】共 %d 项" % len(failed))
        for r in failed:
            lines.append("  - %s: %s" % (r.university, r.error))

    if unchanged:
        lines.append("\n【无变化】共 %d 项" % len(unchanged))

    lines.append("\n" + "=" * 70)
    return "\n".join(lines)


def format_email_html(results: List[ChangeResult]) -> str:
    """格式化邮件HTML内容

    :param results: 变更检测结果列表
    :return: HTML字符串
    """
    changed = [r for r in results if r.is_changed]
    new = [r for r in results if r.is_new]
    failed = [r for r in results if r.error]

    html = "<html><body style='font-family: sans-serif; line-height:1.6'>"
    html += "<h2>考研院校改考监控报告</h2>"

    if changed:
        html += "<h3 style='color:#c0392b'>变更告警(%d)</h3><ul>" % len(changed)
        for r in changed:
            kws = ", ".join(r.keyword_hits) or "无"
            html += (
                "<li><b>%s</b> "
                "<a href='%s'>查看</a><br>"
                "命中关键词: %s</li>"
                % (r.university, r.url, kws)
            )
        html += "</ul>"

    if new:
        html += "<h3 style='color:#2980b9'>首次监控(%d)</h3><ul>" % len(new)
        for r in new:
            kws = ", ".join(r.keyword_hits) or "无"
            html += "<li><b>%s</b> - 命中关键词: %s</li>" % (r.university, kws)
        html += "</ul>"

    if failed:
        html += "<h3 style='color:#7f8c8d'>抓取失败(%d)</h3><ul>" % len(failed)
        for r in failed:
            html += "<li>%s: %s</li>" % (r.university, r.error)
        html += "</ul>"

    if not (changed or new or failed):
        html += "<p>本次监控未发现变更。</p>"

    html += "</body></html>"
    return html


def send_email(email_cfg: EmailConfig, results: List[ChangeResult]) -> bool:
    """发送邮件通知

    :param email_cfg: 邮件配置
    :param results: 变更检测结果
    :return: 是否发送成功
    """
    if not email_cfg.enabled or not email_cfg.to_addrs:
        return False

    # 仅在有变更/首次/失败时发送,减少噪音
    should_send = any(r.is_changed or r.is_new or r.error for r in results)
    if not should_send:
        logger.info("无变更,跳过邮件发送")
        return False

    subject = "考研改考监控报告 - 发现 %d 项变动" % sum(
        1 for r in results if r.is_changed
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = email_cfg.from_addr or email_cfg.smtp_user
    msg["To"] = ", ".join(email_cfg.to_addrs)

    text = format_console(results)
    html = format_email_html(results)
    msg.attach(MIMEText(text, "plain", "utf-8"))
    msg.attach(MIMEText(html, "html", "utf-8"))

    try:
        # 465端口用SSL,其他用STARTTLS
        if email_cfg.smtp_port == 465:
            with smtplib.SMTP_SSL(email_cfg.smtp_host,
                                  email_cfg.smtp_port, timeout=30) as s:
                s.login(email_cfg.smtp_user, email_cfg.smtp_pass)
                s.sendmail(msg["From"], email_cfg.to_addrs, msg.as_string())
        else:
            with smtplib.SMTP(email_cfg.smtp_host,
                              email_cfg.smtp_port, timeout=30) as s:
                s.starttls()
                s.login(email_cfg.smtp_user, email_cfg.smtp_pass)
                s.sendmail(msg["From"], email_cfg.to_addrs, msg.as_string())
        logger.info("邮件已发送至 %s", email_cfg.to_addrs)
        return True
    except Exception as e:
        logger.error("邮件发送失败: %s", e)
        return False
