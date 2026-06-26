@echo off
REM 云境笔记本 Agent — Baseline 评测脚本
REM 用法: 在项目根目录双击运行，或 cmd 里执行

cd /d "%~dp0"

echo [1/3] 安装依赖...
pip install -r requirements.txt -q

echo [2/3] 跑 baseline 评测 (skip-judge 模式，只用规则层打分)...
set AGENT_BASE_URL=https://api.deepseek.com/v1
set AGENT_API_KEY=sk-a14fd8c5627d4027bcb374a23dc5ec7c
set AGENT_MODEL=deepseek-chat
set JUDGE_BASE_URL=https://api.deepseek.com/v1
set JUDGE_API_KEY=sk-a14fd8c5627d4027bcb374a23dc5ec7c
set JUDGE_MODEL=deepseek-chat

python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag baseline --skip-judge

echo.
echo [3/3] 含 LLM-judge 完整评测 (可选，多花约1分钟)...
set /p run_judge="要跑 LLM judge 打分吗? (y/N) "
if /i "%run_judge%"=="y" (
    python eval/run_eval.py --evalset eval/evalset_seed.jsonl --tag baseline-judge
)

echo.
echo 报告在 reports/baseline/report.md
pause
