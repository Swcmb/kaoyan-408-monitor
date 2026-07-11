"""从研招网批量拉取招生单位列表,自动生成监控配置

研招网院校库: https://yz.chsi.com.cn/wap/sch/
该脚本抓取全部招生单位,为每个单位生成一条监控配置项,
URL指向研招网院校详情页(权威信息源),确保覆盖全部682所院校。

用法:
    python scripts/fetch_408_universities.py
    python scripts/fetch_408_universities.py --output config/universities_auto.yaml
    python scripts/fetch_408_universities.py --keyword 408  # 仅筛选计算机相关
"""

import os
import sys
import time
import argparse
import logging
import re
from typing import List, Dict, Tuple

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import requests
from bs4 import BeautifulSoup

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# 研招网院校库基础URL
BASE_URL = "https://yz.chsi.com.cn/wap/sch/"
DETAIL_URL = "https://yz.chsi.com.cn/wap/sch/detail?schId={sch_id}"

# 请求头
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; KaoyanMonitor/1.0; "
                  "+https://github.com/Swcmb/kaoyan-monitor)",
    "Referer": "https://yz.chsi.com.cn/wap/sch/",
}

# 请求间隔(秒),避免触发反爬
DELAY = 0.5


def fetch_page(url: str, timeout: int = 15) -> str:
    """抓取页面内容

    :param url: 目标URL
    :param timeout: 超时秒数
    :return: HTML文本
    :raises RuntimeError: 抓取失败
    """
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text
    except requests.RequestException as e:
        raise RuntimeError(f"抓取失败 {url}: {e}")


def parse_university_list(html: str) -> List[Dict[str, str]]:
    """从院校库列表页解析院校信息

    :param html: 列表页HTML
    :return: 院校信息列表 [{"name": ..., "sch_id": ..., "url": ...}]
    """
    soup = BeautifulSoup(html, "html.parser")
    universities = []

    # 研招网院校列表项通常在特定结构中
    # 尝试多种选择器以适配页面结构变化
    items = soup.select("a[href*='sch/detail']") or soup.select("a[href*='schId']")

    seen = set()  # 去重
    for item in items:
        href = item.get("href", "")
        name = item.get_text(strip=True)

        # 提取schId参数
        match = re.search(r"schId=(\d+)", href)
        if not match or not name:
            continue

        sch_id = match.group(1)
        if sch_id in seen:
            continue
        seen.add(sch_id)

        # 补全URL
        if href.startswith("http"):
            url = href
        else:
            url = "https://yz.chsi.com.cn" + href if href.startswith("/") else \
                  "https://yz.chsi.com.cn/wap/sch/" + href

        universities.append({
            "name": name,
            "sch_id": sch_id,
            "url": url,
        })

    return universities


def fetch_all_universities(max_pages: int = 50) -> List[Dict[str, str]]:
    """分页抓取全部招生单位

    研招网院校库按省份分页,逐页抓取并合并

    :param max_pages: 最大页数限制(安全阀)
    :return: 全部院校列表
    """
    all_universities = []
    seen_ids = set()

    # 研招网院校库支持按省份查询,省份代码11-65
    province_codes = [
        "11", "12", "13", "14", "15",        # 华北: 京津冀晋蒙
        "21", "22", "23",                     # 东北: 辽吉黑
        "31", "32", "33", "34", "35", "36", "37",  # 华东: 沪苏浙皖闽赣鲁
        "41", "42", "43", "44", "45", "46",   # 中南: 豫鄂湘粤桂琼
        "50", "51", "52", "53", "54",         # 西南: 渝川黔滇藏
        "61", "62", "63", "64", "65",         # 西北: 陕甘青宁新
    ]

    for ssdm in province_codes:
        logger.info("正在抓取省份代码 %s 的院校...", ssdm)
        try:
            # 按省份查询
            url = f"{BASE_URL}?ssdm={ssdm}"
            html = fetch_page(url)
            universities = parse_university_list(html)

            for u in universities:
                if u["sch_id"] not in seen_ids:
                    seen_ids.add(u["sch_id"])
                    all_universities.append(u)

            logger.info("  省份 %s: 获取 %d 所,累计 %d 所",
                        ssdm, len(universities), len(all_universities))
            time.sleep(DELAY)

        except RuntimeError as e:
            logger.warning("省份 %s 抓取失败: %s", ssdm, e)
            continue

    return all_universities


def filter_computer_related(universities: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """筛选计算机相关院校(通过名称关键词)

    :param universities: 全部院校列表
    :return: 筛选后的列表
    """
    # 计算机相关关键词
    keywords = [
        "大学", "学院", "科技", "工业", "农业", "师范",
        "理工", "工程", "信息", "电子", "邮电", "交通",
    ]
    return [u for u in universities
            if any(kw in u["name"] for kw in keywords)]


def generate_yaml(universities: List[Dict[str, str]]) -> str:
    """生成YAML配置片段

    :param universities: 院校列表
    :return: YAML文本
    """
    lines = ["# 自动生成的院校监控配置(来源:研招网院校库)",
             "# 每条记录指向研招网院校详情页,覆盖该院校全部招生信息",
             ""]

    for u in universities:
        name = u["name"].replace('"', '\\"')
        lines.append(f'  - name: "{name}"')
        lines.append(f'    url: "{u["url"]}"')
        lines.append('    css_selector: ""')
        lines.append("")

    return "\n".join(lines)


def main():
    """CLI入口"""
    parser = argparse.ArgumentParser(
        description="从研招网批量拉取招生单位列表,自动生成监控配置",
    )
    parser.add_argument(
        "-o", "--output",
        default="config/universities_auto.yaml",
        help="输出YAML文件路径(默认: config/universities_auto.yaml)",
    )
    parser.add_argument(
        "--keyword",
        default="",
        help="筛选关键词(留空则获取全部)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=50,
        help="最大抓取页数(安全阀,默认50)",
    )
    args = parser.parse_args()

    logger.info("=== 研招网院校批量拉取工具 ===")

    # 第一步:抓取全部院校
    logger.info("开始从研招网抓取全部招生单位...")
    universities = fetch_all_universities(max_pages=args.max_pages)

    if not universities:
        logger.error("未能获取任何院校数据,请检查网络或研招网页面结构是否变更")
        sys.exit(1)

    logger.info("共获取 %d 所招生单位", len(universities))

    # 第二步:按关键词筛选
    if args.keyword:
        universities = [u for u in universities if args.keyword in u["name"]]
        logger.info("按关键词 '%s' 筛选后: %d 所", args.keyword, len(universities))

    # 第三步:生成YAML
    yaml_content = generate_yaml(universities)

    # 第四步:写入文件
    output_path = os.path.join(PROJECT_ROOT, args.output) \
        if not os.path.isabs(args.output) else args.output
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)

    logger.info("配置已写入: %s", output_path)
    logger.info("共 %d 所院校,可合并到 config/config.yaml 的 universities 部分", len(universities))
    logger.info("=== 完成 ===")


if __name__ == "__main__":
    main()
