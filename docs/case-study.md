# News Research Agent: Case Study

## Problem

PR specialists need to know what the press has said about a client, a competitor or an issue over a set period, so they can brief the client and decide how to respond. Gathering that by hand means running many searches, checking each story falls inside the right dates, and condensing it all into a neutral summary, which is slow, easy to get wrong, and has to be redone every time the topic or period changes.

## What the system does

It is a single research agent inside a LangGraph workflow (`build_agent_graph` in `agent.py`). In the research step, the model picks which of its two tools to call, with what inputs, and when it has enough. The steps around it (input checks, summary, critique) run in a fixed order. The checks in `evaluator.py` are separate LLM calls, not agents, so this is one agent, not a multi-agent system. All LLM calls go through OpenRouter (`llm.py`), so the model is set by one environment variable.

Step names are in plain English; the code name is in brackets so each step can be traced.

- **Topic Input** (`plan_node` + `evaluate_topic`). Asks for a topic. An LLM fixes typos and rejects topics that are gibberish or too vague. It keeps asking until the topic passes.
- **Time Input** (`plan_node` + `evaluate_time_period`). Asks for a time period. It accepts phrases like "last week" or "past 3 days", fixes typos, and rejects future dates. It keeps asking until the period passes.
- **Research Brief** (`research_brief_node`). Gives the agent the topic, the time period and today's date, and tells it to turn the period into exact start and end dates. On a retry it passes on the critique's feedback instead.
- **Research** (`research_agent_node`, with the tools `search_news` and `read_article` run by a LangGraph `ToolNode`). The model decides each next move. It can search Tavily's news index with a query and a date range of its choosing, read an article's full text (cut to 4,000 characters), or stop. It gets up to 6 tool turns per round. After that it is made to stop (`tool_choice="none"`).
- **Collect** (`collect_node`). Gathers every tool result, leaving out empty or failed ones, and passes them to Summarize. If nothing is left, Summarize receives "No results found."
- **Summarize** (`create_node`). Writes an executive summary of the collected results for the topic.
- **Critique** (`search_critique_node` + `evaluate_critique`, routed by `check_satisfaction_agent`). A "senior editor" check asks whether the summary is comprehensive, neutral and on-topic. If it fails, the feedback goes back to Research Brief, and the agent decides what extra research to do. After 2 retries (3 drafts in total) it accepts the latest draft even if it still failed.
- **Report** (`show_chat` in `app.py`; the `__main__` block in `agent.py` on the command line). In the Briefleaf web app, the summary appears as the first message of a chat. Under it, the specialist can ask follow-up questions, which the same agent answers. The chat is saved along with the step-by-step record of how the agent produced it. On the command line, the summary is printed to the terminal. `python agent.py --baseline` runs the original fixed workflow instead (always 3 queries, top 3 results each, no tool choice), kept to compare against the agent.

## How the work is handed off

There is one agent. Every other step is plain code or a one-off LLM call that does a single job and can't choose what happens next. The diagram colours each step by who does the work:

- **Green: the agent.** The model chooses its next action.
- **Blue: a single LLM call.** A fixed prompt in, one answer out.
- **Grey: plain Python.**
- **Orange: an outside service.**

```mermaid
flowchart TD
    USER(["PR specialist"])
    CHECK["Topic + Time Input<br/>plan_node"]
    EVAL["Input checks<br/>evaluate_topic, evaluate_time_period"]
    BRIEF["Research Brief<br/>research_brief_node"]
    AGENT{{"Research agent<br/>research_agent_node<br/>chooses: search, read, or stop"}}
    TOOLS["Tools<br/>ToolNode runs search_news, read_article"]
    TAVILY[("Tavily<br/>news search, article text")]
    COLLECT["Collect<br/>collect_node"]
    SUMMARY["Summarize<br/>create_node"]
    CRITIQUE["Critique<br/>evaluate_critique"]
    ROUTE{"Retry?<br/>search_critique_node"}
    REPORT(["Report"])

    USER -- "topic, time period" --> CHECK
    CHECK -- "raw text" --> EVAL
    EVAL -- "valid? corrected text" --> CHECK
    CHECK -- "topic, time_period" --> BRIEF
    BRIEF -- "messages: task, dates, today" --> AGENT
    AGENT -- "tool_calls" --> TOOLS
    TOOLS -- "query + dates, or URL" --> TAVILY
    TAVILY -- "articles" --> TOOLS
    TOOLS -- "tool results added to messages" --> AGENT
    AGENT -- "no tool call: done<br/>(forced after 6 tool turns)" --> COLLECT
    COLLECT -- "search_results" --> SUMMARY
    SUMMARY -- "summary" --> CRITIQUE
    CRITIQUE -- "pass/fail + feedback" --> ROUTE
    ROUTE -- "fail, retries left:<br/>critique_feedback" --> BRIEF
    ROUTE -- "pass, or 2 retries used:<br/>summary, critique_passed" --> REPORT

    classDef agent fill:#d3f9d8,stroke:#2b8a3e,stroke-width:2px,color:#1d2b22
    classDef llm fill:#e7f5ff,stroke:#1c7ed6,color:#1d2b22
    classDef code fill:#f1f3f5,stroke:#868e96,color:#1d2b22
    classDef ext fill:#fff4e6,stroke:#e8590c,color:#1d2b22
    class AGENT agent
    class EVAL,SUMMARY,CRITIQUE llm
    class CHECK,BRIEF,TOOLS,COLLECT,ROUTE code
    class TAVILY ext
```

**What carries the handoffs.** Steps never call each other. They all read and write one shared LangGraph state object (`AgentState`), and the labels on the arrows are the state fields each step writes. Small routing functions in code read the state to pick the next step:
- `route_research` sends the run to Tools if the agent asked for a tool, otherwise to Collect.
- `check_satisfaction_agent` sends it back to Research Brief or ends it.

| Step | Done by | Reads | Hands off |
| --- | --- | --- | --- |
| Topic + Time Input | Code, with two LLM checks | what the specialist typed | `topic`, `time_period` |
| Research Brief | Code | `topic`, `time_period`; on a retry, `critique_feedback` | `messages` (the agent's instructions), `tool_rounds` reset to 0 |
| Research agent | **The agent** | `messages` (everything it has seen so far) | `messages` + a decision: which tool, with what inputs, or stop |
| Tools | Code, calling Tavily | the agent's tool calls | tool results, added to `messages` |
| Collect | Code | every tool result in `messages` | `search_results` (empty and failed lookups dropped) |
| Summarize | One LLM call | `topic`, `search_results` | `summary` |
| Critique | One LLM call, then code | `topic`, `summary`, `loop_count` | `is_satisfactory`, `critique_passed`, `critique_feedback`, `loop_count` |

**Two loops, two different deciders.**
- **Agent ⇄ Tools:** the model decides how many times to go round. Code caps it at 6 tool turns per round, then calls the model with `tool_choice="none"` so it has to stop.
- **Critique → Research Brief:** code decides, from the critique's pass/fail and the retry count (at most 2 retries). The agent never sees the draft summary, only the editor's feedback, and it chooses what extra research would fix it.

**In the web app,** input works differently:
- The topic is checked once, when it's saved, by `evaluate_topic`.
- The dates come from the dropdown and are worked out by code, so `evaluate_time_period` isn't used.
- The graph starts at Research Brief (`build_agent_graph(interactive=False)`).

**Follow-up questions** reuse the same agent node and tools in a smaller graph (`build_followup_graph`):

```mermaid
flowchart LR
    Q(["Question"]) -- "report + first 15,000 chars of sources<br/>+ chat so far + question" --> A{{"Research agent<br/>same node"}}
    A -- "tool_calls, only if needed" --> T["Tools"]
    T -- "tool results" --> A
    A -- "no tool call" --> ANS(["Answer"])

    classDef agent fill:#d3f9d8,stroke:#2b8a3e,stroke-width:2px,color:#1d2b22
    classDef code fill:#f1f3f5,stroke:#868e96,color:#1d2b22
    class A agent
    class T code
```

## Evaluation: what failed and what changed

The fixed test set has 10 cases with fixed past date windows: 7 companies, the EU AI Act, a one-day window for Apple, and a made-up company that should get "no coverage found". Each case ran once with the editor check and once without. A separate judge model (ERNIE 5.5 Flash) graded every report blind; it never saw which mode produced it. A report passes only if it's on topic, grounded in its sources, inside the window, covers the main stories, and neutral. The method is in [`eval/README.md`](../eval/README.md).

| Run | With editor check | Without | Avg URLs cited | Avg time with / without check |
| --- | --- | --- | --- | --- |
| Before fixes (`eval/results/2026-11-25`) | 2/10 | 0/10 | 0 | 138 s / 88 s |
| After fixes (`eval/results/2026-12-02`) | 4/10 | 4/10 | ~7 | 248 s / 76 s |

**What failed (before):**
- **Facts from outside the sources.** 15 of 20 reports added company profiles, figures and executives' names from the model's own memory.
  - Cause: the summary prompt never said "sources only".
  - Why the editor check missed it: the check never saw the sources.
- **Old news presented as current.** 6 reports did this. The summary step was never told the date window.
- **No citations.** No report cited a single source.
- **Honest answers rejected.** The editor check rejected the honest "no coverage" answer for the made-up company twice, under a rule that marks "No results found" as invalid. That forced 17 searches and 6 minutes, and the writer padded the report with unrelated recalls.
- **Misleading crashes.** 3 runs crashed on a busy free model (503). The error message wrongly blamed missing tool support.

**What changed (commit `3ff13cb`):**
- **Summary step:**
  - uses only the numbered sources and cites `[n]` after every claim
  - reports only events inside the window, labelling anything older as background
  - says plainly when there's no coverage
  - ends with a Sources list
- **Editor check:** now sees the sources and the window, and accepts an honest "no coverage" report. Its feedback now reaches the writer as well as the researcher.
- **Errors:** model calls retry 429/503 errors, and only real tool-support errors are reported as such.

**What the after-fix run shows:**
- **Better overall.** Pass rates doubled with the check and went from 0 to 4 without it. Citations went from none to about 7 per report.
- **The editor check no longer adds measurable value.** Both modes pass 4/10. It costs over 3× the time, mainly on cases where it asked for rewrites (Tesla 569 s, EU AI Act 665 s).
- **Grounding is still the one failure left.** Every remaining failure is "grounded", now mostly at a smaller scale:
  - background financials with no source (Ryanair, Apple)
  - citations pointing at the wrong source number, or at numbers that don't exist
- **The new check can still backfire.** With the check, the made-up company now fails on mis-cited sources. Without it, the report passes.

**Limits:** one run per case per mode, so a difference of 1–2 passes is within noise. The judge is an LLM, and its reasons are saved in `runs.jsonl` for checking by hand. Both the agent and the judge are free models.

## Open questions

1. **Has it run end to end?** The agent was tested with a fake model and a fake Tavily, not with real ones. A real run is needed before any results go in this case study.
2. **The model picks the dates, and nothing checks them afterwards.** `search_news` passes the agent's start and end dates to Tavily, so the date window is now enforced at search time. But the agent could pick the wrong dates, and Summarize and Critique never see the time period. How often stories fall outside the window is [X]. Should this be described as a known limitation?
3. **A failed draft can still become the final report, but the web app now says so.** When retries run out, the latest draft is kept. The run records this in `critique_passed`, and the web app shows a warning above the report with the editor's last feedback. On the command line the only sign is still a console line printed during the run. How often this happens is [X]. Should the case study present the warning as a deliberate design choice (show a best-effort report, clearly labelled, rather than nothing)?
4. **Sources may not appear in the summary.** URLs are passed to Summarize, but its prompt doesn't ask for citations, so whether the report cites sources depends on the model. A PR specialist would usually need to show where coverage appeared. Should we claim the output is sourced?
5. **Which model should the results be reported for?** Results will depend on the OpenRouter model. A free model is cheaper to test but rate-limited, and may log prompts; a paid one is closer to what a PR team would actually use.
6. **The step names are no longer in the README.** The plain-English names above came from the README's old Flow section, and the current README uses the code names. Keep these names, or match the README?
7. **Numbers to measure later.** Nothing has been measured yet, including:
   - pass rate, agent vs baseline: [X]% vs [X]%
   - how often the critique fails: [X]%
   - average drafts per run: [X]
   - tool calls per run: [X]
   - time per run: [X] s
