# 考研院校改考提醒

> 轻量级监控工具,追踪考研院校招生简章/科目设置变动,重点关注 408、22408 等计算机科目改考。

## 特性

- **极低性能消耗**:纯 Python 标准库 + 3 个轻量依赖,无浏览器、无 Web 框架,内存 <50MB
- **哈希变更检测**:SHA256 对比正文,精准发现内容变动
- **关键词扫描**:自动识别 408/22408/自命题/改考 等关键词
- **JSON 哈希存储**:轻量级文件存储,无需数据库
- **控制台输出**:直接打印监控结果

## 快速开始

### 1. 安装

```bash
git clone https://github.com/Swcmb/kaoyan-monitor.git
cd kaoyan-monitor
pip install -r requirements.txt
```

### 2. 配置监控目标

编辑 `config/config.yaml`,添加需要监控的院校:

```yaml
universities:
  - name: "清华大学"
    url: "https://www.cs.tsinghua.edu.cn/info/1023/3001.htm"
    css_selector: ""  # 可选,留空提取整页正文
```

### 3. 运行

```bash
# 单次运行(控制台输出)
python -m src.main

# 指定配置文件
python -m src.main -c config/config.yaml

# 详细日志
python -m src.main -v
```

## 项目结构

```
kaoyan-monitor/
├── config/config.yaml      # 院校与关键词配置
├── src/
│   ├── config.py           # 配置加载
│   ├── crawler.py          # 轻量级爬虫(requests+BeautifulSoup)
│   ├── comparator.py       # 哈希对比与关键词扫描
│   └── main.py             # CLI 入口
├── scripts/run.sh          # cron 入口脚本
└── data/                   # 哈希文件(运行时生成)
```

## 调度

通过系统 cron 定时执行:

```bash
# 编辑 crontab
crontab -e

# 添加(每日8点和20点执行)
0 8,20 * * * /path/to/kaoyan-monitor/scripts/run.sh >> /path/to/logs/cron.log 2>&1
```

## 性能指标

| 指标 | 数值 |
|------|------|
| 依赖包数 | 3 个(requests/bs4/pyyaml) |
| 单次运行(10个URL) | <30 秒 |
| 内存占用 | <50 MB |
| 哈希文件大小 | ~2 KB |

## License

MITNC-1.0
