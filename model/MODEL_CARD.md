# xeditai-prompt

xeditai-prompt is based on Bonsai (`Ternary-Bonsai-2.5-27B-PTQ1_0`, derived from `Qwen/Qwen3.8-27B`).

The model prepares evidence-backed implementation briefs for human review as a local System 1 front-end guarding privacy, compliance, and teamwork. It can request approved evidence through the host. It has no authority to edit files, book trades, or deploy software.

See the [technical write-up](https://xeditai.com/blog/xeditai-prompt-open-weight-llm-privacy-compliance-teamwork) for full horizontal data flows and metric tables.

## Standalone artifact (revision 7)

| Property | Value |
|---|---|
| File | [`xeditai-prompt-r7.gguf`](https://huggingface.co/xeditai/xeditai-prompt-GGUF/blob/main/xeditai-prompt-r7.gguf) ([Hugging Face repo](https://huggingface.co/xeditai/xeditai-prompt-GGUF)) |
| Size | `6,390,327,616` bytes (`5.95 GiB`) |
| SHA-256 | `eab0fe537ce2e621eebefaf0121dfe2aa62c49d86b7ab660d3f60e1b1003fa81` |
| Tensors | `851` (`847` `PTQ1_0` preserved byte-for-byte; `4` merged into `F32` with Hadamard alignment) |
| Merged weights | `blk.63.attn_k.weight`, `blk.63.attn_output.weight`, `blk.63.attn_q.weight`, `blk.63.attn_v.weight` |
| Training | LoRA `r=8`, `alpha=16.0`, `112` actions, `1` epoch (`2,306.65 s`, peak `9,457` / `8,583 MiB`), dev loss `0.371058` -> `0.355628` |
| Runtime | `llama.cpp-prism` (`llama-server`), `-c 8192 -np 1 -ngl 99 --tensor-split 1,1 --reasoning off --min-p 0`, zero external adapters |
| Throughput (2x RTX 3060) | Prompt eval: `461–692 tok/s` • Generation: `25.6–39.2 tok/s` |

## Standalone Verification

| Suite | Scope | Result | Notes |
|---|---|---|---|
| **Artifact Checks** | `test_release_file`, `test_single_file_load`, `test_workflow_results` | **3 / 3 PASS (12.45 s)** | Verified GGUF magic/SHA-256, `/health: ok`, `adapters: []`, `models: ["xeditai-prompt"]` |
| **Plugin & Live MCP Suite** | `unittest discover -v` (`XEDITAI_LIVE=1`, `TUNRAI_BLUEPRINT` set) | **52 / 52 PASS (23.57 s)** | `0` skipped; includes live `test_stdio` against `127.0.0.1:11527` |
| **Isolated PG Regression** | `kafka`, `pnl`, `rounding` (`9` scoped lookups) | **3 / 3 READY** | `0` gaps, `9/9` bindings, exact SHA-256 match against `fixtures/regression.json` |

### Isolated PostgreSQL Workflow Breakdown

| Workflow | Calls | Bindings Retrieved | Chars / Bytes | Status | SHA-256 |
|---|---:|---|---:|---|---|
| `kafka` (`multi_order_booking`) | `6` | `workflow_spec`, `trade_booking_rules`, `architecture_guidance`, `prompt_guidance` (`4/4`) | `3,241 / 3,241` | `ready` | `1d34d41cbc2af957e6bff804e6cf24807c05199096574593fbba6fa0e0bde739` |
| `pnl` (`live_pnl_and_risk`) | `3` | `workflow_spec`, `prompt_guidance` (`2/2`) | `1,444 / 1,452` | `ready` | `24feaff28142aa55864eb5830c428660174b6038c599550cf31dff58f2c20f2c` |
| `rounding` (`t1_risk_to_order`) | `4` | `workflow_spec`, `trade_booking_rules`, `prompt_guidance` (`3/3`) | `2,500 / 2,500` | `ready` | `d1fa59d21267dbc6bdd98f8052fae56dc12178cbce145c86f212eb49a2361145` |

## Historical Downstream Baseline (Two-File Revision 7 Pilot)

| Benchmark Group | Raw Sol | `xeditai-prompt` + Sol | Raw Luna | `xeditai-prompt` + Luna |
|---|---:|---:|---:|---:|
| **6 Held-Out Sealed Cases** | `6 / 18` | `17 / 18` | `6 / 18` | `15 / 18` |
| **Live P&L Workflow** | `1 / 4` | `4 / 4` | `0 / 4` | `4 / 4` |
| **T+1 Risk Adjustments** | `2 / 4` | `4 / 4` | `1 / 4` | `4 / 4` |
| **8 Completed Pairs Total** | `9 / 26` | `25 / 26` | `7 / 26` | `23 / 26` |
| **Mean Quality Grade (0–5)** | `3.55` | `4.10` | `3.00` | `3.75` |
| **Kafka Follow-Up Check** | `0 / 5` | `4 / 5` | `0 / 5` | `3 / 5` |

Prior two-file adapter tests and downstream Sol/Luna implementation scores apply to the earlier two-file system (`PTQ1_0` + LoRA); the standalone `rounding` brief is byte-identical, and the `kafka` and `pnl` standalone wording shifts were reviewed and signed off against those baselines.

See the [license](../LICENSE) and [attribution notice](../NOTICE).
