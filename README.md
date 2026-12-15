# xeditai-prompt

The release target is a runnable **xeditai-prompt** model with tests and benchmarks tied to its exact file hash. Users should be able to load it directly. See the [model card](model/MODEL_CARD.md) for release criteria.

The v0.1.0 tag covers the plugin and the earlier development package. The [Apache-2.0 license](LICENSE) and [attribution](NOTICE) accompany the plugin.

Run a local MCP server to enhance prompts and prepare evidence-backed briefs. Review the resulting text before execution. Both the default and trade-demo profiles use xeditai-prompt on loopback. The trade-demo profile uses synthetic data.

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

These tests cover the plugin. Report the model checksum, inference settings and workflow results separately.
