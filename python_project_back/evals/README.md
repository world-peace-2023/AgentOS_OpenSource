# RAG / RAGS 评测说明

## 目标

这里的评测优先衡量检索质量，而不是只看大模型最终回答。默认不会调用 LLM，也不会写入对话历史，适合频繁回归测试。

当前实现是一个本地轻量版 RAGS/RAGAS 风格评测，不额外依赖第三方在线评测框架，核心关注：

- 检索是否命中期望文件、切片、关键词。
- 最终上下文是否能支撑用户问题。
- 引用是否有风险，例如旧切片没有 parent chunk。
- 可选评估答案是否覆盖期望关键词。

## 样本格式

每行一个 JSON：

```json
{"id":"case-001","question":"数据挖掘有哪些常见方法？","kb_id":1,"expected_keywords":["分类","聚类"],"expected_file_ids":[1],"expected_chunk_ids":[],"expected_answer_keywords":["分类","聚类"]}
```

字段说明：

- `question`：用户问题，必填。
- `kb_id`：限定知识库，可选。
- `expected_keywords`：期望在检索片段中命中的关键词。
- `expected_file_ids`：期望命中的文件 ID。
- `expected_chunk_ids`：期望命中的 child 或 parent chunk ID。
- `expected_answer_keywords`：可选，仅 `--with-answer` 时用于评估答案关键词。

## 运行

只评估检索：

```bash
python evals/rag_eval.py --samples evals/rag_eval_samples.example.jsonl --user-id 1
```

评估检索并调用 LLM 生成答案：

```bash
python evals/rag_eval.py --samples evals/rag_eval_samples.example.jsonl --user-id 1 --with-answer
```

保存报告：

```bash
python evals/rag_eval.py --samples evals/rag_eval_samples.example.jsonl --user-id 1 --output reports/rag_eval.json
```

设置回归阈值，低于阈值时命令返回失败：

```bash
python evals/rag_eval.py --samples evals/rag_eval_samples.example.jsonl --user-id 1 --min-retrieval-score 0.5 --min-context-score 0.4
```

单条问题快速诊断：

```bash
python scripts/retrieval_check.py --query "数据挖掘有哪些常见方法" --kb-id 1 --expected-keyword 数据挖掘 --top-k 5
```

## 指标

- `file_recall_at_5/10`：期望文件是否在前 5/10 个引用中出现。
- `file_mrr`：期望文件首次命中的倒数排名。
- `chunk_recall_at_5/10`：期望切片是否在前 5/10 个引用中出现。
- `chunk_mrr`：期望切片首次命中的倒数排名。
- `keyword_recall_at_5/10`：期望关键词是否在前 5/10 个片段中出现。
- `context_precision_proxy`：问题关键词与最终引用片段的重合覆盖度，用作上下文精确度的轻量代理指标。
- `context_support_score`：综合引用覆盖、rerank 分数、RRF 分数得到的上下文支撑度。
- `answer_keyword_score`：可选，答案中命中的关键词比例。

报告中的 `summary.rags` 会给出三个综合分：

- `retrieval_score`：检索综合分。
- `context_score`：上下文支撑综合分。
- `answer_score`：答案关键词覆盖分，仅 `--with-answer` 时更有意义。

## 诊断字段

- `semantic_candidate_count`：语义召回候选数。
- `keyword_candidate_count`：关键词召回候选数。
- `source_distribution`：最终融合结果中 semantic/keyword 的贡献分布。
- `top_semantic_candidates`：语义召回前几条候选，便于判断 embedding 是否正常。
- `top_keyword_candidates`：关键词召回前几条候选。
- `small_to_big_warning`：旧文档未重新解析时会提示 parent chunk 缺失。
