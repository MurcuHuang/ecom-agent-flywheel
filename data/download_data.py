# -*- coding: utf-8 -*-
"""下载真实电商客服对话数据。

主数据源: ECD (E-commerce Dialogue Corpus)
  - 来源: 淘宝真实客服多轮对话, COLING 2018 论文
    "Modeling Multi-turn Conversation with Deep Utterance Aggregation" 官方发布
  - 规模: 训练集 100 万 session-response 对, 平均 5.5 轮/会话
  - 格式: label \t 上下文utterance(\t分隔) \t response
  - 无需申请, Google Drive 直接下载 (国内网络需代理, 或在 AutoDL 上用学术加速)

可选数据源: JDDC (京东客服对话大赛语料, 100万+真实多轮对话)
  - 需在 https://jddc.jd.com 签协议申请, 周期约 1-2 周, 来得及就申请, 简历上更亮眼

用法:
  pip install gdown
  python data/download_data.py
"""
import os
import sys
import zipfile

ECD_GDRIVE_ID = "154J-neBo20ABtSmJDvm7DK0eTuieAuvw"
RAW_DIR = os.path.join(os.path.dirname(__file__), "raw")


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    out = os.path.join(RAW_DIR, "ECD.zip")
    if os.path.exists(out):
        print(f"已存在: {out}")
    else:
        import gdown
        print("从 Google Drive 下载 ECD 语料 (~数百MB)...")
        gdown.download(id=ECD_GDRIVE_ID, output=out, quiet=False)
    print("解压...")
    with zipfile.ZipFile(out) as z:
        z.extractall(RAW_DIR)
    print(f"完成。原始文件位于 {RAW_DIR}/ ,接下来运行: python data/process_ecd.py")


if __name__ == "__main__":
    sys.exit(main())
