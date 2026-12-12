# Briefleaf demo

▶️ **[Watch the demo on YouTube (2 min 21 s)](https://youtu.be/iLPhCFclaRM)** · or [download the MP4](briefleaf-demo.mp4)

[![Demo preview](briefleaf-demo-preview.gif)](https://youtu.be/iLPhCFclaRM)

A real, unedited run, recorded on 12 December 2026: live news, the free default model, and nothing scripted except the clicks. While the agent works, the video plays at 3–4× speed, shown by a badge in the corner.

**Scenario:** you handle PR for Ryanair. A passenger data breach is in the news this week. What is the press saying, and what should the spokesperson say?

## Talk track

What to say over each part. Bold lines are the one thing to land if time is short.

| Time | On screen | Say |
| --- | --- | --- |
| 0:00 | Title card | "Briefleaf is an AI research agent for PR specialists. Here's a real crisis from this week: a Ryanair data breach." |
| 0:07 | Topics screen | "A PR specialist tracks clients, competitors and issues. They live here as topics." |
| 0:11 | Typing the topic, choosing *Last week* | "I add the topic and pick the period: today, last week, last month or custom dates." |
| 0:21 | *Topic saved* | "An AI check makes sure the topic is specific enough before anything runs." |
| 0:28 | Run → steps stream in | **"This is the agent at work. Nobody scripted these searches: the AI chose the search terms and the dates, read the results, and decided to open a full article."** |
| 0:40 | *Research complete* → draft → editor check | "It decides when it has enough. A separate AI call writes the brief from those sources only, and an AI editor checks it against them." |
| 0:47 | The report | **"The brief: key developments first, older events labelled as background, and every claim cited to a source."** |
| 1:06 | Sources list | "Every source is a link, so nothing goes to a client unchecked." |
| 1:12 | *How the agent produced this report* | "Full transparency: every search and every article behind the report." |
| 1:27 | Follow-up: regulators and fines | "Now I ask what a client would ask. The agent decides whether it needs to search again, and here it does." |
| 1:40 | Its answer | **"It found no sign of regulators acting, and it says so instead of making something up. That honesty is the point."** |
| 1:48 | Follow-up: talking points | "Then I turn coverage into action: talking points for the spokesperson." |
| 1:56 | Talking points | "This time it didn't need to search. Each point comes straight from the coverage, with its source." |
| 2:03 | Sidebar, Topics | "Every run is saved, with its report, follow-ups and steps, and one click runs the topic again tomorrow." |
| 2:11 | End card | "One agent, visible at every step, grounded in real sources. The [case study](../case-study.md) shows how I tested it and what I fixed." |

**If someone asks "is it actually an agent?":** yes, in the research step. The model chooses which tool to call (search or read), with what inputs, and when to stop. The steps around it (writing, editing) are fixed. The [case study diagram](../case-study.md#3-how-it-works) shows which parts are which.

**If someone asks "how good is it?":** on 10 fixed test cases, graded blind by a second AI model, 4 out of 10 reports passed all five checks after the fixes, up from 0–2. Reports went from no citations to about 7 each. Most failures are a cited figure that isn't in the source. It's the main open problem, and it's listed in the case study.

## Presenting live instead

Use the live app at **[briefleaf.streamlit.app](https://briefleaf.streamlit.app/)** (it asks for the password set in its Secrets), or run `streamlit run app.py` locally, and follow the same steps. Two tips:
- **Run the topic once before the meeting.** Free models can take a few minutes, and the finished chat stays in the sidebar. Open it from there, then ask a follow-up live.
- **Pick a story that broke in the last few days,** so the date filter and the "background" labelling have something to show.

## Re-recording the video

Before an interview, re-record so the news is fresh. Edit the scenario at the top of [`tools/demo/record_demo.py`](../../tools/demo/record_demo.py) (topic and questions) and the title card in [`compose_demo.py`](../../tools/demo/compose_demo.py). Then:

```bash
pip install websockets pillow        # plus ffmpeg (brew install ffmpeg) and Google Chrome
NEWS_AGENT_DATA_DIR=build/demo-data streamlit run app.py --server.port 8660   # clean app, in one terminal
python tools/demo/record_demo.py     # drives a headless Chrome and records every frame
python tools/demo/compose_demo.py    # adds captions and cards → docs/demo/briefleaf-demo.mp4
```

The recorder uses its own temporary Chrome profile, never your normal one.
