# 考研院校改考提醒

> 轻量级监控工具,追踪考研院校招生简章/科目设置变动,重点关注 408、22408 等计算机科目改考。

## 特性

- **极低性能消耗**:纯 Python 标准库 + 3 个轻量依赖,无浏览器、无 Web 框架,内存 <50MB
- **哈希变更检测**:SHA256 对比正文,精准发现内容变动
- **内容差分高亮**:difflib 计算变更行,输出差分摘要(V4.0)
- **关键词扫描**:自动识别 408/22408/自命题/改考 等关键词
- **多通知方式**:控制台 + 邮件(HTML) + 钉钉/企业微信/Telegram 机器人(V4.0)
- **静态Web仪表盘**:每次运行生成HTML报告,可部署GitHub Pages(V3.0)
- **环境变量配置**:支持 CI/Secrets 覆盖配置(V2.0)
- **零服务器成本**:支持 GitHub Actions 定时运行,或本地 cron
- **SQLite 快照**:完整保留历史,可回溯任意时点内容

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

# 强制发送邮件(需配置 SMTP)
python -m src.main --notify-email

# 详细日志
python -m src.main -v
```

## 部署方式

### 方式一:GitHub Actions(推荐,零成本)

1. Fork 本仓库
2. 在仓库 Settings → Secrets 中添加邮件配置(可选):
   - `KAOYAN_SMTP_HOST`、`KAOYAN_SMTP_USER`、`KAOYAN_SMTP_PASS`
3. 工作流将每日北京时间 08:00 与 20:00 自动执行
4. 可在 Actions 页面手动触发

### 方式二:本地 cron

```bash
# 编辑 crontab
crontab -e

# 添加(每日8点和20点执行)
0 8,20 * * * /path/to/kaoyan-monitor/scripts/run.sh >> /path/to/logs/cron.log 2>&1
```

## 项目结构

```
kaoyan-monitor/
├── config/config.yaml      # 院校与关键词配置
├── src/
│   ├── config.py           # 配置加载(支持环境变量覆盖)
│   ├── crawler.py          # 轻量级爬虫(requests+BeautifulSoup)
│   ├── comparator.py       # 哈希对比与关键词扫描
│   ├── differ.py           # 内容差分计算(difflib)
│   ├── storage.py          # SQLite 快照存储
│   ├── notifier.py         # 控制台+邮件通知
│   ├── webhook.py          # 钉钉/企业微信/Telegram机器人
│   ├── reporter.py         # 静态HTML仪表盘生成
│   └── main.py             # CLI 入口
├── tests/test_core.py      # 单元测试(19项)
├── scripts/run.sh          # cron 入口脚本
├── .github/workflows/      # GitHub Actions 工作流
└── data/                   # SQLite数据库+HTML报告(运行时生成)
```

## 邮件通知配置

在 `config/config.yaml` 中启用:

```yaml
email:
  enabled: true
  smtp_host: "smtp.qq.com"
  smtp_port: 465
  smtp_user: "your@qq.com"
  smtp_pass: "授权码(非登录密码)"
  from_addr: "your@qq.com"
  to_addrs:
    - "receiver@example.com"
```

支持 QQ邮箱、Gmail、Outlook 等常见 SMTP 服务。

## Webhook 机器人通知(V4.0)

在 `config/config.yaml` 中配置,或通过环境变量注入:

```yaml
webhooks:
  dingtalk:
    url: "https://oapi.dingtalk.com/robot/send?access_token=xxx"
    secret: ""
  wechat_work:
    url: "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx"
  telegram:
    bot_token: "123456:ABC-DEF"
    chat_id: "your_chat_id"
```

环境变量:`KAOYAN_DINGTALK_URL` / `KAOYAN_WECHAT_URL` / `KAOYAN_TG_TOKEN` / `KAOYAN_TG_CHAT`

## 测试

```bash
python -m pytest tests/ -v
```

## 版本历史

| 版本 | 主要特性 |
|------|---------|
| v1.0.0 | 爬虫+哈希检测+关键词扫描+控制台/邮件+SQLite+GitHub Actions |
| v2.0.0 | 环境变量配置覆盖+日志轮转+扩充院校列表 |
| v3.0.0 | 静态HTML仪表盘+XSS防护+历史快照展示 |
| v4.0.0 | 内容差分高亮(difflib)+钉钉/企业微信/Telegram机器人通知 |

## 性能指标

| 指标 | 数值 |
|------|------|
| 依赖包数 | 3 个(requests/bs4/pyyaml) |
| 单次运行(10个URL) | <30 秒 |
| 内存占用 | <50 MB |
| 数据库大小 | ~100 KB/次快照 |
| 单元测试 | 19 项全部通过 |

## License

MIT
