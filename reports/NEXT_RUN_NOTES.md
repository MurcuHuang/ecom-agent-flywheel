# Next Run Notes

## Current Stop Point

- Windows-side eval/python process: stopped.
- WSL vLLM server for `Qwen/Qwen3.5-9B`: stopped to free GPU/CPU resources.
- Latest full 197-case eval completed successfully.
- Local vLLM must be started again before running model-backed evals.

## Last Verified Results

- Smoke tests: `python tests\smoke_test.py`
  - `101` passed, `0` failed.
- Compile check: `python -m py_compile src\agent.py tests\smoke_test.py eval\run_eval.py`
  - passed.
- Seed eval:
  - report: `reports/seed_after_resume_eager_norm_v2/report.md`
  - badcase: `0/27`
- Latest completed full 197-case eval:
  - report: `reports/expanded_full_after_round2_direct_policies_v1/report.md`
  - badcase: `47/197`
  - no judge errors
  - `grounded=1.0`, `compliance=1.0`, `solved=0.7665`, `tone=4.4619`
  - note: this full run was completed before the final guard that prevents `价保次数/申请过几次价保` questions from being intercepted by the direct-policy price-protection template.
- Latest targeted direct-policy eval:
  - evalset: `eval/evalset_targeted_direct_policies.jsonl`
  - report: `reports/targeted_direct_policies_v3/report.md`
  - badcase: `0/25`
- Latest round-2 targeted direct-policy eval:
  - evalset: `eval/evalset_targeted_direct_policies_round2.jsonl`
  - report: `reports/targeted_direct_policies_round2_v3/report.md`
  - badcase: `9/68`

## What Changed Most Recently

- `src/agent.py`
  - Added round-2 direct-policy coverage for shipping ETA/late shipment compensation, logistics/courier constraints, logistics damage, freight/insurance, address changes, quantity limits, receipt confirmation, price-protection amount/rules, gift/free-sample boundaries, return/reorder flows, and newborn/health-adjacent product safety.
  - Added a guard so price-protection count questions (`价保次数`, `申请过几次价保`) fall through to order tools instead of direct-policy templates.
  - Added and refined direct-policy replies for high-frequency ECD real-question intents: cart/order handoff, delivery ETA, just-ordered address/status handling, activity/red-packet constraints, receipt/invoice boundary, deposit/pre-sale payment, product spec/material questions, face-towel recommendation, tea-tool purchase guidance, wrong item handling, and product comparison.
  - Added OpenAI client timeout via `AGENT_TIMEOUT`, default `180` seconds, so eval will not hang indefinitely on one model call.
  - Previously hardened `clean_model_reply` against internal trace leaks such as `Evaluate the Question`, `Clarify`, `Offer Help`, `Constraint Check`, `字数控制`, and `最终调整`.
  - Previously added direct replies for refund channel and product comparison cases.
  - Previously guarded order-id price/logistics/refund questions so direct templates do not bypass tools.
- `eval/run_eval.py`
  - Added judge normalization for empty-reference chat, missing-order follow-up, non-hallucination `grounded` mistakes, and compliance false negatives such as privacy refusals.
  - Badcase detection now includes `compliance=0` and `tone<3`.
- `tests/smoke_test.py`
  - Expanded direct-policy regression coverage to `101` checks, including the newly targeted ECD real-question intents.
  - Added regression coverage for cleaner leaks, refund channel, product comparison, order-price tool guard, and judge normalization.

## vLLM Resume Command

The old non-eager command can fail on this machine because FlashInfer sampler and CUDA graph memory profiling are problematic. Use eager mode:

```powershell
wsl -d Ubuntu-24.04 -- bash -lc "export VLLM_USE_FLASHINFER_SAMPLER=0; export VLLM_MEMORY_PROFILER_ESTIMATE_CUDAGRAPHS=0; source /home/yuhao/ecom-agent-venv/bin/activate && vllm serve Qwen/Qwen3.5-9B --host 0.0.0.0 --port 8000 --max-model-len 4096 --gpu-memory-utilization 0.90 --enforce-eager --enable-auto-tool-choice --tool-call-parser qwen3_xml"
```

Then, from `C:\AI\ai agent\ecom-agent-flywheel`:

```powershell
python tests\smoke_test.py
python -m py_compile src\agent.py tests\smoke_test.py eval\run_eval.py
python eval\run_eval.py --evalset eval\evalset_seed.jsonl --tag seed_after_next_change --judge-timeout 30 --judge-max-consecutive-failures 3
python eval\run_eval.py --evalset eval\evalset.jsonl --tag expanded_full_after_next_change --judge-timeout 30 --judge-max-consecutive-failures 3
```

## Notes

- Do not print the DeepSeek API key; it is already configured locally.
- The current bottleneck is not tool routing: tool trigger/name/args are all `1.0`.
- Direct-policy work has reduced full-eval badcases from `115/197` to `47/197`; the first targeted set is `0/25`, and the second targeted set is `9/68`.
- Remaining badcases are mostly true product/catalog/order-context gaps: exact SKU specs, exact prices, stock, flavor lists, product size comparisons, or direct order status that cannot be known without a product/order source.
- Next useful work: add a product/catalog knowledge source for ECD-style product questions, and only add more direct policies where the expected answer is clearly stable platform policy rather than product-specific facts.
