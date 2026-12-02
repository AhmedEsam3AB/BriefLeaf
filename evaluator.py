from dotenv import load_dotenv
from datetime import datetime
load_dotenv()

from llm import get_llm, with_schema
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

llm = get_llm(temperature=0)

from typing import Optional

class EvaluationResult(BaseModel):
    is_valid: bool = Field(description="Whether the input is valid and clear (after correction if possible)")
    feedback: str = Field(description="Feedback on what is wrong or needs clarification")
    corrected_value: Optional[str] = Field(default=None, description="The corrected input text if there were typos or minor issues. If no correction needed, this should be the original input.")

def evaluate_topic(topic: str) -> EvaluationResult:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an evaluator for a news research agent. Check if the user's topic is clear and specific. If there are typos, correct them. If the topic is gibberish or too vague, mark as invalid."),
        ("user", "Topic: {topic}")
    ])
    chain = prompt | with_schema(llm, EvaluationResult)
    res = chain.invoke({"topic": topic})
    # Fallback if LLM doesn't populate corrected_value
    if res.corrected_value is None:
        res.corrected_value = topic
    return res

def evaluate_time_period(time_period: str) -> EvaluationResult:
    current_date = datetime.now().strftime("%Y-%m-%d")
    prompt = ChatPromptTemplate.from_messages([
        ("system", f"You are an evaluator. Current Date: {current_date}. Check if the time period is a valid duration, date range, or natural language reference relative to the current date (e.g., 'today', 'yesterday', 'last month', 'this week', 'past 3 days'). Fix any typos (e.g., 'lst week' -> 'last week'). Future dates are invalid."),
        ("user", "Time Period: {time_period}")
    ])
    chain = prompt | with_schema(llm, EvaluationResult)
    res = chain.invoke({"time_period": time_period})
    if res.corrected_value is None:
        res.corrected_value = time_period
    return res

def evaluate_queries(original_topic: str, queries: list[str]) -> EvaluationResult:
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an evaluator. Check if the generated search queries are relevant to the topic and time period, and diverse enough."),
        ("user", "Topic: {topic}\nQueries: {queries}")
    ])
    chain = prompt | with_schema(llm, EvaluationResult)
    return chain.invoke({"topic": original_topic, "queries": str(queries)})

SOURCES_LIMIT = 40000  # characters of numbered sources given to the writer and the editor


def number_sources(search_results: str) -> str:
    """Number each article in collect_node's output ([1], [2], ...) so claims can cite them."""
    if not search_results or search_results.strip() == "No results found.":
        return "(no sources were found)"
    blocks = [b.strip() for b in search_results.split("\n---\n") if b.strip()]
    return "\n\n".join(f"[{i}] {b}" for i, b in enumerate(blocks, 1))[:SOURCES_LIMIT]


def evaluate_critique(topic: str, summary: str, time_period: str = "", search_results: str = "") -> EvaluationResult:
    """Editor check. Grades the brief against the sources it was written from.

    Before the evaluation (eval/), this check saw only the topic and the summary, so it could not
    catch claims missing from the sources. It also rejected honest "no coverage" reports.
    """
    prompt = ChatPromptTemplate.from_messages([
        ("system",
         "You are a senior editor checking a news coverage brief for a PR specialist against the numbered "
         "sources it was written from. Mark it valid only if ALL of these hold:\n"
         "1. Every specific claim (names, numbers, events, quotes) is stated in the sources and cited with [n].\n"
         "2. Events presented as news fall inside the period; anything older is labelled as background.\n"
         "3. It covers the main stories in the sources.\n"
         "4. The tone is neutral and factual.\n"
         "If the sources contain little or no coverage of the topic, a brief that says so plainly and invents "
         "nothing is VALID. When invalid, the feedback must be specific: list each unsupported claim, each "
         "out-of-period item and each missing story, so the writer can fix them."),
        ("user", "Topic: {topic}\nPeriod: {time_period}\n\nSOURCES:\n{sources}\n\nBRIEF:\n{summary}"),
    ])
    chain = prompt | with_schema(llm, EvaluationResult)
    return chain.invoke({"topic": topic, "time_period": time_period or "not specified",
                         "sources": number_sources(search_results), "summary": summary})
