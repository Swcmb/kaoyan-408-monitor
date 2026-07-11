"""差分模块 - 计算文本变更差异,使用标准库difflib"""

import difflib
from typing import List, Tuple


def compute_diff(old_text: str, new_text: str,
                 context_lines: int = 2) -> Tuple[str, List[str]]:
    """计算两段文本的差异

    :param old_text: 旧文本
    :param new_text: 新文本
    :param context_lines: 上下文行数
    :return: (统一diff格式字符串, 变更行摘要列表)
    """
    old_lines = old_text.splitlines() if old_text else []
    new_lines = new_text.splitlines() if new_text else []

    # 生成统一diff
    differ = difflib.unified_diff(
        old_lines, new_lines,
        fromfile="旧版本", tofile="新版本",
        lineterm="",
        n=context_lines,
    )
    diff_text = "\n".join(differ)

    # 提取变更行摘要(仅新增的行,最多20行)
    added = []
    for line in new_lines:
        if line not in old_lines and len(added) < 20:
            added.append(line)

    return diff_text, added


def summarize_changes(added_lines: List[str], max_chars: int = 500) -> str:
    """生成变更摘要文本

    :param added_lines: 新增行列表
    :param max_chars: 最大字符数
    :return: 摘要字符串
    """
    if not added_lines:
        return "未检测到新增内容行"
    summary = "\n".join("+ " + line for line in added_lines)
    if len(summary) > max_chars:
        summary = summary[:max_chars] + "\n...(更多变更请查看完整报告)"
    return summary
