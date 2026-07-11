#!/usr/bin/env bash
# 考研改考监控 - cron 定时任务入口脚本
# 用法: 在 crontab 中添加,例如每日8点和20点执行:
#   0 8,20 * * * /path/to/kaoyan-monitor/scripts/run.sh >> /path/to/logs/cron.log 2>&1

set -euo pipefail

# 定位项目根目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

# Python 解释器(优先使用虚拟环境)
if [ -f "$PROJECT_ROOT/.venv/bin/python" ]; then
    PYTHON="$PROJECT_ROOT/.venv/bin/python"
else
    PYTHON="$(command -v python3 || command -v python)"
fi

# 执行监控
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 开始执行考研改考监控..."
"$PYTHON" -m src.main "$@"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 监控执行完毕"
