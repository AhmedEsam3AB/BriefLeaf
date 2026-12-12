<p align="center">
  <img src="assets/briefleaf-logo.svg" alt="Briefleaf" width="260">
</p>

<p align="center">
  <b>An AI research agent for PR specialists.</b><br>
  Pick a topic and a date range. Watch the agent search the news. Get a cited brief you can question.
</p>

<p align="center">
  <a href="https://briefleaf.streamlit.app/"><b>🌐 Live Demo</b></a> &nbsp;·&nbsp; <a href="https://youtu.be/iLPhCFclaRM"><b>▶️ Watch the 2-minute demo</b></a> &nbsp;·&nbsp; <a href="docs/case-study.md"><b>📄 Read the case study</b></a>
</p>

[![Briefleaf demo: a real run on this week's Ryanair data breach](docs/demo/briefleaf-demo-preview.gif)](https://youtu.be/iLPhCFclaRM)

## What it does

- **Researches on its own.** One AI agent decides what to search, which articles to read in full, and when it has enough.
- **Shows its work.** Every search, article and decision streams in live.
- **Writes a cited brief.** It uses only facts from the articles found, cites each claim, and keeps to the date range.
- **Answers follow-ups.** You can ask questions under the brief. The same agent answers, and searches again only if it needs to.

## How it works

```mermaid
flowchart LR
    U(["Topic + dates"]) --> A{{"Research agent"}}
    A -- "search / read" --> T[("Tavily news")]
    T --> A
    A -- "has enough" --> W["Write cited brief"]
    W --> E["Editor check"]
    E -- "needs work" --> A
    E -- "approved" --> R(["Report + chat"])
```

Built with LangGraph. The case study has the [full diagram and handoffs](docs/case-study.md#3-how-it-works).

## Results

On a fixed set of 10 test cases, graded blind by a second AI model:

| | Pass rate | Citations per report |
| --- | --- | --- |
| Before fixes | 0–20% | 0 |
| After fixes | **40%** | ~7 |

The case study covers [what failed and what changed](docs/case-study.md#6-what-failed-and-what-changed).

## Quick start

Requires Python 3.9+, an [OpenRouter key](https://openrouter.ai/keys) and a [Tavily key](https://app.tavily.com). The free tiers are enough.

```bash
pip install -r requirements.txt
cp .env.example .env        # then add your keys
streamlit run app.py        # web app
python agent.py             # or: command line
```

### Settings (`.env`)

| Variable | Required | Purpose |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | ✅ | Model access through OpenRouter |
| `TAVILY_API_KEY` | ✅ | News search |
| `OPENROUTER_MODEL` | | Model to use. It must support tool calling. Default: `nvidia/nemotron-3.5-super-vl:free` |
| `OPENROUTER_MAX_TOKENS` | | Caps reply length (useful on free accounts) |
| `APP_PASSWORD` | | Web app: asks for this password first. Set it on any public deployment |

## Deploy (Streamlit Community Cloud)

1. At [share.streamlit.io](https://share.streamlit.io): **Create app**, then this repo, branch `main`, file `app.py`.
2. Under **Advanced settings**, pick Python 3.12 and paste your settings into **Secrets**:
   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-..."
   TAVILY_API_KEY = "tvly-..."
   APP_PASSWORD = "choose-a-password"
   ```
3. **Deploy.** Saved topics and chats are shared by everyone using the app, and they reset when it restarts.

## Run the tests

```bash
python eval/run_eval.py
```

This runs the 10 test cases with and without the editor check, grades each report, and writes the results to `eval/results/<date>/`. See [`eval/README.md`](eval/README.md).

## Project structure

| Path | What's in it |
| --- | --- |
| [`app.py`](app.py) | Briefleaf web app (Streamlit): topics, live agent view, follow-up chat, saved chats |
| [`agent.py`](agent.py) | The agent: LangGraph graphs, nodes and tools. Also the command line (`--baseline` runs the original fixed workflow) |
| [`evaluator.py`](evaluator.py) | AI checks: topic, dates, and the editor check |
| [`llm.py`](llm.py) | OpenRouter client, and structured output that works even on models without native support |
| [`storage.py`](storage.py) | Saves topics and chats as JSON in `data/` |
| [`eval/`](eval) | Test set, test runner, results |
| [`docs/`](docs) | Case study, screenshots, and the [demo talk track](docs/demo/README.md) ([video on YouTube](https://youtu.be/iLPhCFclaRM)) |
| [`tools/demo/`](tools/demo) | Scripts that record and caption the demo video |
| [`assets/`](assets), [`.streamlit/`](.streamlit) | Logo and theme |

## Known limitations

- Reports still sometimes include unsourced background figures or cite the wrong source. This is the main open problem; see [what's next](docs/case-study.md#7-whats-next).
- Free models can be slow or briefly unavailable. Calls retry automatically.
- The web app is single-user. Clicking elsewhere during a run stops that run.
