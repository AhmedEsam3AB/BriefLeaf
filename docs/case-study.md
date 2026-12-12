<p align="center">
  <img src="../assets/briefleaf-logo.svg" alt="Briefleaf" width="260">
</p>

# Briefleaf: Case Study

**An AI research agent that turns "what did the press say about X last week?" into a sourced brief that a PR specialist can question.**

| | |
| --- | --- |
| **Who it's for** | PR specialists tracking clients, competitors and issues |
| **What it does** | Searches the news for a topic and date range, writes a cited brief, then answers follow-up questions |
| **How it was tested** | 10 fixed test cases, graded blind by a second AI model on 5 checks |
| **Result** | Pass rate went from **0–20% to 40%** after fixing what the tests exposed; reports went from **0 to ~7 citations** each |

---

## 1. The problem

PR specialists need to know what the press said about a client, competitor or issue over a set period, so they can brief the client and decide how to respond.

Doing it by hand is slow and error-prone:
- many searches
- checking every story falls inside the right dates
- condensing it all into a neutral summary
- starting over whenever the topic or period changes

## 2. The product

▶️ **[Watch the 2-minute demo](https://youtu.be/iLPhCFclaRM)**: a real run on this week's Ryanair data breach. A [talk track for presenting](demo/README.md) goes with it.

| 1. Save the topics you track | 2. Watch the agent research | 3. Read the brief, ask follow-ups |
| --- | --- | --- |
| ![Topics screen](images/topics.jpg) | ![Live run](images/live-run.jpg) | ![Report](images/report.jpg) |
| Topic + time period: Today, Last week, Last month or custom dates. | Every search, article and decision appears live, so you can see why the brief says what it says. | Every claim is cited. Questions go to the same agent, which searches again only if it needs to. |

![Follow-up question answered with a fresh search](images/follow-up.jpg)

## 3. How it works

**There is one AI agent.** It decides what to search, what to read, and when it has enough. Everything around it is either plain code or a single, fixed AI call.

```mermaid
flowchart TD
    U(["PR specialist<br/>topic + dates"]) --> B["Brief<br/>code"]
    B --> A{{"Research agent<br/>AI decides: search, read or stop"}}
    A -- "search / read" --> T[("Tavily<br/>news search")]
    T -- "articles" --> A
    A -- "has enough" --> W["Write the brief<br/>AI, sources only, cited"]
    W --> E["Editor check<br/>AI"]
    E -- "needs work (max 2 retries)" --> B
    E -- "approved" --> R(["Report + follow-up chat"])

    classDef agent fill:#d3f9d8,stroke:#2b8a3e,stroke-width:2px,color:#1d2b22
    classDef llm fill:#e7f5ff,stroke:#1c7ed6,color:#1d2b22
    classDef code fill:#f1f3f5,stroke:#868e96,color:#1d2b22
    classDef ext fill:#fff4e6,stroke:#e8590c,color:#1d2b22
    class A agent
    class W,E llm
    class B code
    class T ext
```

🟩 the agent (makes decisions) · 🟦 a single AI call (fixed job) · ⬜ plain code · 🟧 outside service

<details>
<summary><b>For technical readers: how the steps hand off work</b></summary>

- **Framework:** LangGraph. Steps never call each other; they read and write one shared state object (`AgentState` in `agent.py`), and small routing functions pick the next step.
- **Two loops, two deciders:**
  - **Agent ⇄ tools:** the model decides how many times to go round. Code caps it at 6 tool turns per round, then forces a stop with `tool_choice="none"`.
  - **Editor → brief:** code decides, from the editor's verdict and a retry count (at most 2).
- **Tools:** `search_news(query, start_date, end_date)` (Tavily, news only, date-filtered) and `read_article(url)` (full text, cut to 4,000 characters).
- **Models:** any OpenRouter model with tool calling. Default: `nvidia/nemotron-3.5-super-vl:free`.
- **Follow-ups:** the same agent node and tools run in a smaller graph, seeded with the report and its sources.

| Step | Done by | Reads | Hands off |
| --- | --- | --- | --- |
| Brief | code | topic, dates, editor feedback on a retry | the agent's instructions |
| Research agent | **the agent** | everything it has seen so far | a tool call, or "done" |
| Tools | code + Tavily | the agent's tool calls | articles |
| Collect | code | all tool results | the source list |
| Write | one AI call | numbered sources, dates, editor feedback | the cited brief |
| Editor check | one AI call + code | brief, sources, dates | pass / fail + feedback |

</details>

## 4. How it was tested

| | |
| --- | --- |
| **Test set** | 10 fixed cases: 7 companies, 1 policy issue, a one-day window, and a **made-up company** whose right answer is "no coverage" |
| **Compared** | The agent **with** the editor check vs **without** it |
| **Grader** | A different AI model (ERNIE 5.5 Flash), blind to which version wrote each report |
| **Pass =** | all 5 checks: on topic · **grounded in its sources** · inside the dates · covers the main stories · neutral |

Method and raw results: [`eval/`](../eval/README.md).

## 5. Results

| | With editor check | Without editor check | Citations per report |
| --- | --- | --- | --- |
| **Before fixes** | 2 / 10 | 0 / 10 | 0 |
| **After fixes** | **4 / 10** | **4 / 10** | ~7 |

| Failure (of 20 reports) | Before | After |
| --- | --- | --- |
| Claims not found in the sources | 18 | 12 |
| Old news presented as current | 6 | 1 |
| Missed the main stories | 2 | 0 |
| Not neutral | 2 | 0 |

**Takeaways**
- **Testing found the real problem.** The agent searched well. The failures came from the writing step adding facts from the model's own memory.
- **Fixing the prompt beat adding checks.** Telling the writer "sources only, cite everything" raised both versions to 4/10.
- **The editor check didn't earn its cost.** After the fixes, it matched the no-check version (4/10) but took **3× longer** (248 s vs 76 s on average).

## 6. What failed, and what changed

| What failed | Evidence | What changed | After |
| --- | --- | --- | --- |
| **Invented facts** | 18 of 20 reports added profiles, figures or names that weren't in any source | Writer uses only numbered sources and cites `[n]` after every claim | 12 of 20 |
| **No citations** | 0 sources cited in 20 reports | Writer ends every brief with a Sources list | ~7 per report |
| **Old news as new** | 6 reports presented older events as current | Writer is told the dates and labels anything older as background | 1 of 20 |
| **Editor couldn't see sources** | It approved reports with invented facts | Editor now checks the brief against the sources and dates | – |
| **Editor punished honesty** | It rejected "no coverage found" for the made-up company twice, forcing 17 searches and 6 minutes | An honest "no coverage" brief now passes | Without the check, this case now passes |
| **Misleading errors** | 3 runs crashed on a busy free model, reported as "model doesn't support tools" | Retries on 429/503; errors now say what really happened | 0 crashes |

## 7. What's next

| Still open | Next step |
| --- | --- |
| Background figures with no source (e.g. financials) | Drop unsourced background, or check each number against the sources before showing it |
| Citations sometimes point at the wrong source | Have the writer quote the exact sentence it cites, and check it in code |
| The topic check rejects plain company names ("Nintendo") as too vague | Loosen it: a company name is a normal PR topic |
| One run per case, so ±1–2 passes is noise | Run each case 3–5 times before drawing conclusions |
| The editor check costs 3× the time for no measured gain | Make it optional, or run it only when the brief cites few sources |

---

**Stack:** Python · LangGraph · OpenRouter (free models) · Tavily · Streamlit · Streamlit Community Cloud
**Code:** [`agent.py`](../agent.py) (agent and graphs) · [`app.py`](../app.py) (web app) · [`eval/`](../eval) (tests)
