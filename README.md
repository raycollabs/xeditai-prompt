# xeditai-prompt v0.1.0 · model revision 7

The plugin and revision 7 adapter are licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) for attribution. Download the [PTQ1_0 base weights](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/blob/main/Ternary-Bonsai-2.5-27B-PTQ1_0.gguf) separately.

Run a local MCP server to enhance prompts and prepare evidence-backed briefs. Review the resulting text before execution. The default profile uses a loopback model. The trade-demo profile uses synthetic data.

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

## Run

Check the packaged adapter.

```bash
python serve.py --verify-only
```

Supply the base model and llama.cpp Prism executable through BASE_GGUF and LLAMA_SERVER. See the [model card](model/MODEL_CARD.md). Skip startup if the qualified service already runs on 127.0.0.1 port 11527.

```bash
python serve.py --base "$BASE_GGUF" --server "$LLAMA_SERVER"
```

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

For integration qualification, point TUNRAI_SETTINGS to an external settings file containing the passwords map for tunrai_runtime. Set TUNRAI_DATABASE to the prepared database name. Use a read-only role with access to the pinned exchange-reference revision 3, trading-reporting-v4 revision 1, policy projection and published prompt checklist. The integration suite needs PostgreSQL on loopback and the live adapter file accessible from this host. It does not provision records.

```bash
python -B qualify.py --settings "$TUNRAI_SETTINGS" --database "$TUNRAI_DATABASE" --blueprint "$TUNRAI_BLUEPRINT" --port 54410
```

The command checks the three regression briefs, ordered tool lookups, scale and hashes. A missing lookup or changed output fails qualification. Credentials, raw tool results and model training data are excluded from this repository.
