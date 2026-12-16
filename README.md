# xeditai-prompt

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Blog](https://img.shields.io/badge/Blog-xeditai.com-green)](https://xeditai.com/blog/xeditai-prompt-open-weight-llm-privacy-compliance-teamwork)
[![Hugging Face GGUF](https://img.shields.io/badge/Hugging%20Face-xeditai%2Fxeditai--prompt--GGUF-orange?logo=huggingface)](https://huggingface.co/xeditai/xeditai-prompt-GGUF)
[![GitHub Reader](https://img.shields.io/badge/GitHub-raycollabs%2Fxeditai--prompt--reader-black?logo=github)](https://github.com/raycollabs/xeditai-prompt-reader)

**xeditai-prompt** is a 27B open-weight System 1 model and local MCP server built not just for token efficiency, but to guard **privacy**, **compliance**, and **teamwork** when coding agents build from short prompts. See the [technical write-up](https://xeditai.com/blog/xeditai-prompt-open-weight-llm-privacy-compliance-teamwork) and [model card](model/MODEL_CARD.md) for architecture, data flows, and verified metrics.

The v0.1.0 tag covers the plugin and the earlier development package. The [Apache-2.0 license](LICENSE) and [attribution](NOTICE) accompany the plugin.

Run the local MCP server to enhance prompts and prepare evidence-backed implementation briefs before a coding agent edits files:
- **Privacy (`copied_sources`):** blocks verbatim reproduction of private source locators, revisions, or passages and runs a single repair pass with the copied source withheld.
- **Compliance (`brief_coverage`):** enforces required operational clauses (partial-fill quantities, replay recovery, Kafka acknowledgement boundaries) and returns `unavailable` if requirements remain unmet.
- **Teamwork:** turns short user drafts into verified implementation briefs (`prepare_brief`, `enhance_prompt`) with scoped evidence lookups (`workflow_spec`, `trade_booking_rules`, `architecture_guidance`, `prompt_guidance`).

Both the default and trade-demo profiles use xeditai-prompt on loopback. The trade-demo profile uses synthetic data.

## Links, Install & Run

| Channel / Tool | Link or Status | Command / Instructions |
|---|---|---|
| **Technical Write-Up** | [xeditai.com/blog/xeditai-prompt-...](https://xeditai.com/blog/xeditai-prompt-open-weight-llm-privacy-compliance-teamwork) | Architecture, horizontal data flows, and full metric tables |
| **Hugging Face (Model)** | [xeditai/xeditai-prompt-GGUF](https://huggingface.co/xeditai/xeditai-prompt-GGUF) | `hf download xeditai/xeditai-prompt-GGUF xeditai-prompt-r7.gguf --local-dir ./model` |
| **GitHub (MCP Plugin)** | [raycollabs/xeditai-prompt](https://github.com/raycollabs/xeditai-prompt) | `git clone --recursive https://github.com/raycollabs/xeditai-prompt.git` |
| **GitHub (Reader Submodule)** | [raycollabs/xeditai-prompt-reader](https://github.com/raycollabs/xeditai-prompt-reader) | Pinned at `vendor/xeditai-prompt-reader` (`v0.1.0` / `0bed6f4`) |
| **pip (Python Dependencies)** | Repo requirements (Python 3.11+; no PyPI package) | `python -m pip install -r requirements.txt` (or `requirements-win-py313.lock` on Windows Py 3.13) |
| **llama.cpp-prism (Inference)** | Required runtime for `PTQ1_0` | `python serve.py --model model/xeditai-prompt-r7.gguf --server llama-server` |
| **MCP Server & Tests** | Stdio MCP (`prepare_brief`, `enhance_prompt`) | `python server.py` • `XEDITAI_LIVE=1 python -B -m unittest discover -v` |
| **Ollama** | To be published soon | Standard quantization build planned for Ollama; use `llama.cpp-prism` for `PTQ1_0` today |

## Setup

Use Python 3.11 or later. The tested Windows configuration uses CPython 3.13 and Git Bash. Run these commands from the checkout root. Fetch the pinned Tunrai reader before running the complete suite. It includes only open source modules used by the plugin. It excludes commercial packs and the private platform history.

```bash
git submodule update --init --recursive
```

```bash
python -m venv .venv
```

```bash
source .venv/Scripts/activate
```

```bash
python -m pip install -r requirements-win-py313.lock
```

Use requirements.txt for other supported Python environments. The optional xeditai-ctx client is independent of this server.

## Connect the plugin

Download `xeditai-prompt-r7.gguf` from [xeditai/xeditai-prompt-GGUF](https://huggingface.co/xeditai/xeditai-prompt-GGUF) and start the tested xeditai-prompt model with a compatible local inference server on port 11527 (for example `python serve.py --model path/to/xeditai-prompt-r7.gguf`). The plugin connects to that server. Use `qualify.py` for standalone qualification; `--base` on `serve.py` and `--legacy-lora` on `qualify.py` apply only to the earlier two-file development package.

In the MCP client, register the absolute path of the virtual environment Python executable with the absolute path of server.py as the argument. Use stdio. The following command starts the same server from an activated environment.

```bash
python server.py
```

Call prepare_brief with draft “Change the banner heading to Booking history.” Use enhance_prompt for a reviewed rewrite. The skills in .agents and .claude provide the edit, submit and cancel flow. Keep machine settings outside version control. Treat custom profile commands as executable code.

## Verification

Run the local suite. Set XEDITAI_LIVE=1 to include the live MCP check. Set TUNRAI_BLUEPRINT to the separately licensed idempotency-blueprint.md file for the authoritative contract check. The plugin verifies its digest before use.

```bash
python -B -m unittest discover -v
```

These tests cover the plugin (`52/52` passing with `XEDITAI_LIVE=1` and `TUNRAI_BLUEPRINT` set against standalone `xeditai-prompt-r7.gguf` on `127.0.0.1:11527`). See the [model card](model/MODEL_CARD.md) and [technical write-up](https://xeditai.com/blog/xeditai-prompt-open-weight-llm-privacy-compliance-teamwork) for checksum, inference settings, and workflow benchmark details.
