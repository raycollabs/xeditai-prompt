# xeditai-prompt

xeditai-prompt is based on Bonsai.

The model prepares implementation briefs for human review. It can request approved evidence through the host. It has no authority to book trades or deploy software.

## Standalone artifact (revision 7)

| Property | Value |
|---|---|
| File | [`xeditai-prompt-r7.gguf`](https://huggingface.co/xeditai/xeditai-prompt-GGUF/blob/main/xeditai-prompt-r7.gguf) ([Hugging Face repo](https://huggingface.co/xeditai/xeditai-prompt-GGUF)) |
| Size | `6,390,327,616` bytes |
| SHA-256 | `eab0fe537ce2e621eebefaf0121dfe2aa62c49d86b7ab660d3f60e1b1003fa81` |
| Tensors | `851` (`847` preserved from `PTQ1_0`; `4` merged into `F32` with Hadamard alignment) |
| Merged weights | `blk.63.attn_k.weight`, `blk.63.attn_output.weight`, `blk.63.attn_q.weight`, `blk.63.attn_v.weight` |
| Runtime | `llama.cpp-prism` (`llama-server`), `-c 8192 -np 1 -ngl 99 --tensor-split 1,1 --reasoning off --min-p 0`, zero external adapters |

## Verification

- **Artifact checks:** `test_release_file`, `test_single_file_load`, and `test_workflow_results` passed (`3/3`).
- **Workflow benchmark:** Isolated PostgreSQL regression across `kafka` (6 calls, 4/4 bindings), `pnl` (3 calls, 2/2 bindings), and `rounding` (4 calls, 3/3 bindings) passed `3/3` (`ready`, zero coverage gaps, exact SHA-256 match against `fixtures/regression.json`).
- **Plugin suite:** `52/52` passed (`XEDITAI_LIVE=1` and `TUNRAI_BLUEPRINT` set, live `test_stdio` against `127.0.0.1:11527`).

## Earlier development evidence

Revision 7 used 112 supervised assistant actions. Mean loss on ten development actions fell from 0.371058 to 0.355628. Prior two-file adapter tests and downstream Sol/Luna implementation scores apply to the earlier system; the `kafka` and `pnl` standalone wording shifts were reviewed and signed off against those baselines.

See the [license](../LICENSE) and [attribution notice](../NOTICE).
