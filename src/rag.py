# -*- coding: utf-8 -*-
"""轻量 RAG: 知识库按标题切块 + jieba 分词 + BM25 检索。

刻意选择 BM25 而非向量库:评测时零 GPU 依赖、可解释、够用。
README 中讨论了升级到 bge 向量检索的时机(知识库>500块、口语化改写多时)。
"""
import os
import re

import jieba
from rank_bm25 import BM25Okapi


class Retriever:
    def __init__(self, kb_dir: str):
        self.chunks = []  # [{"source", "title", "text"}]
        for fname in sorted(os.listdir(kb_dir)):
            if not fname.endswith(".md"):
                continue
            with open(os.path.join(kb_dir, fname), encoding="utf-8") as f:
                content = f.read()
            # 按二级标题切块,带上文档名作为上下文
            doc_title = fname[:-3]
            sections = re.split(r"\n(?=## )", content)
            for sec in sections:
                text = sec.strip()
                if len(text) < 20:
                    continue
                m = re.match(r"#+ (.+)", text)
                title = m.group(1).strip() if m else doc_title
                self.chunks.append({"source": doc_title, "title": title,
                                    "text": f"[{doc_title} - {title}]\n{text}"})
        self._bm25 = BM25Okapi([list(jieba.cut(c["text"])) for c in self.chunks])

    def retrieve(self, query: str, k: int = 3) -> list:
        scores = self._bm25.get_scores(list(jieba.cut(query)))
        ranked = sorted(zip(scores, range(len(self.chunks))), reverse=True)[:k]
        return [self.chunks[i] for s, i in ranked if s > 0]
