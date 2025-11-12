"""State management for LangGraph agent."""

from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State shared across the agent and tools."""

    technology: str
    max_repos: int
    repositories: list[dict]
    analyzed_repos: list[dict]
    patterns: list[dict]
    best_practices: list[str]
    architecture: dict
    tutorial_structure: dict
    tutorial_content: dict
    quality_score: float
    errors: list[str]
    progress: int
    current_step: str
    messages: Annotated[list[BaseMessage], add_messages]  # For LangGraph message handling

