"""变更检测模块 - 哈希对比与关键词扫描"""

import re
import hashlib
from dataclasses import dataclass, field
from typing import List


@dataclass
class ChangeResult:
    """单次变更检测结果"""
    university: str
    url: str
    is_changed: bool
    is_new: bool                      # 是否为首次抓取(无历史)
    old_hash: str = ""
    new_hash: str = ""
    keyword_hits: List[str] = field(default_factory=list)
    error: str = ""                   # 抓取失败时填充
    diff_summary: str = ""            # 变更差分摘要(V4.0新增)


def compute_hash(text: str) -> str:
    """计算文本的SHA256哈希

    :param text: 正文文本
    :return: 64位十六进制哈希串
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def scan_keywords(text: str, keywords: List[str]) -> List[str]:
    """扫描文本中出现的关键词

    :param text: 正文文本
    :param keywords: 关键词列表
    :return: 命中的关键词列表(去重)
    """
    if not text or not keywords:
        return []
    hits = set()
    for kw in keywords:
        # 使用正则边界匹配,避免"408"误命中长数字串
        # 对纯数字关键词使用单词边界,对中文直接包含匹配
        if kw.isdigit():
            pattern = r"(?<!\d)" + re.escape(kw) + r"(?!\d)"
            if re.search(pattern, text):
                hits.add(kw)
        else:
            if kw in text:
                hits.add(kw)
    return sorted(hits)


def compare(university: str, url: str, new_text: str,
            old_hash: str, keywords: List[str]) -> ChangeResult:
    """对比新文本与旧哈希,返回变更结果

    :param university: 院校名称
    :param url: 目标URL
    :param new_text: 新抓取的正文
    :param old_hash: 上次快照哈希(空表示首次)
    :param keywords: 监控关键词
    :return: ChangeResult
    """
    new_hash = compute_hash(new_text)

    # 首次抓取,无历史基线
    if not old_hash:
        return ChangeResult(
            university=university,
            url=url,
            is_changed=False,
            is_new=True,
            new_hash=new_hash,
            keyword_hits=scan_keywords(new_text, keywords),
        )

    # 哈希相同,内容未变
    if new_hash == old_hash:
        return ChangeResult(
            university=university,
            url=url,
            is_changed=False,
            is_new=False,
            old_hash=old_hash,
            new_hash=new_hash,
        )

    # 内容变更,扫描关键词
    return ChangeResult(
        university=university,
        url=url,
        is_changed=True,
        is_new=False,
        old_hash=old_hash,
        new_hash=new_hash,
        keyword_hits=scan_keywords(new_text, keywords),
    )
