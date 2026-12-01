# -*- coding: utf-8 -*-
"""按顺序运行 03 及以后的分析脚本（需要 data/clean 下已有 comext_long.csv 和 uk_imports.csv）。"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = ["03_build_panel.py", "04_descriptives.py", "05_main_models.py", "06_event_study.py",
           "07_robustness.py", "08_magnitude.py", "10_extension_destinations.py", "11_brand_registrations.py",
           "09_results_summary.py"]  # 09 汇总需要读取 10 的结果

if __name__ == "__main__":
    env = {**os.environ, "PYTHONUTF8": "1"}
    for s in SCRIPTS:
        print(f"=== {s} ===", flush=True)
        r = subprocess.run([sys.executable, str(HERE / s)], cwd=str(HERE), env=env)
        if r.returncode != 0:
            sys.exit(f"{s} 运行失败（返回码 {r.returncode}）")
    print("全部完成")
