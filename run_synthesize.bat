@echo off
cd /d "%~dp0"

echo Installing dependencies...
pip install -r requirements.txt -q

echo Synthesizing 2000 SFT samples (10-15 min)...
python flywheel/synthesize.py --n 2000 --badcase reports/baseline3/records.jsonl --out flywheel/sft_round1.json

echo Done! Output: flywheel/sft_round1.json
pause
