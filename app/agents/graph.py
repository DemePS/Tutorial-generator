"""LangGraph workflow for tutorial generation - Single Agent with Tools."""

import json
from typing import Literal

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode
from loguru import logger

from app.agents.state import AgentState
from app.agents.tools import (
    analyze_repository_structure,
    calculate_quality_score,
    get_repository_code_samples,
    search_github_repositories,
    synthesize_patterns,
)
from app.config import get_settings

settings = get_settings()

# Initialize LLM
llm = ChatAnthropic(
    model="claude-3-haiku-20240307",
    temperature=0.7,
    max_tokens=4096,
    api_key=settings.anthropic_api_key,
)

# Define tools
tools = [
    search_github_repositories,
    analyze_repository_structure,
    get_repository_code_samples,
    synthesize_patterns,
    calculate_quality_score,
]

# Bind tools to LLM
llm_with_tools = llm.bind_tools(tools)
tool_node = ToolNode(tools)


def tutorial_agent(state: AgentState) -> dict:
    """
    Single agent that orchestrates tutorial generation.
    Uses LLM to decide which tools to call and generates content.
    """
    technology = state["technology"]
    max_repos = state["max_repos"]
    progress = state.get("progress", 0)
    repositories = state.get("repositories", [])
    analyzed_repos = state.get("analyzed_repos", [])
    patterns = state.get("patterns", [])
    tutorial_content = state.get("tutorial_content", {})
    messages = state.get("messages", [])
    
    logger.info(f"Tutorial Agent: Progress {progress}% for {technology}, Step: {state.get('current_step', 'unknown')}")
    
    # Build system prompt based on current progress
    if progress == 0:
        # Step 1: Search for repositories
        system_prompt = f"""You are generating a tutorial for {technology}. 

First, search for production repositories using the search_github_repositories tool.
Query: "{technology} production best practices"
Max results: {max_repos}

Call the tool now."""
        new_messages = [SystemMessage(content=system_prompt)]
        
    elif progress < 40 and repositories and len(analyzed_repos) < len(repositories):
        # Step 2: Analyze repositories
        repo_names = [r["full_name"] for r in repositories]
        remaining = [r for r in repositories if r["full_name"] not in [ar.get("repo", {}).get("full_name") for ar in analyzed_repos]]
        
        if remaining:
            next_repo = remaining[0]
            system_prompt = f"""Analyze the repository: {next_repo['full_name']}

1. Call analyze_repository_structure(repo_url="{next_repo['full_name']}")
2. Then get code samples from key files using get_repository_code_samples()

Process this repository now."""
            new_messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"Repository to analyze: {next_repo['full_name']}"),
            ]
        else:
            # All repos analyzed, move to synthesis
            system_prompt = f"""All {len(repositories)} repositories analyzed. Now synthesize patterns using synthesize_patterns tool."""
            new_messages = [SystemMessage(content=system_prompt)]
        
    elif progress >= 40 and analyzed_repos and not patterns:
        # Step 3: Synthesize patterns
        system_prompt = f"""You've analyzed {len(analyzed_repos)} repositories.

Now synthesize patterns using synthesize_patterns tool. Pass the analyzed_repos list."""
        new_messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Analyzed {len(analyzed_repos)} repositories ready for synthesis."),
        ]
        
    elif progress >= 60 and patterns and not tutorial_content:
        # Step 4: Generate tutorial content (no tools, just LLM)
        system_prompt = f"""Generate a comprehensive tutorial for {technology} with these sections:
1. Introduction - Overview of {technology}
2. Getting Started - Setup and installation
3. Architecture Patterns - Common patterns from production repos
4. Best Practices - Industry best practices
5. Code Examples - Working examples
6. Deployment - Production deployment guide

Generate detailed, production-focused content. You have data from {len(analyzed_repos)} repositories."""
        new_messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Patterns: {len(patterns)} patterns. Best practices: {len(state.get('best_practices', []))} items."),
        ]
        
    elif progress >= 90 and tutorial_content:
        # Step 5: Quality assurance
        system_prompt = f"""Calculate quality score using calculate_quality_score tool.

Pass tutorial_content and errors list to the tool."""
        new_messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content="Calculate quality score for the generated tutorial."),
        ]
    else:
        # Default: continue workflow
        system_prompt = f"""Continue generating the tutorial for {technology}. 
Current progress: {progress}%
Use appropriate tools or generate content as needed."""
        new_messages = [SystemMessage(content=system_prompt)]
    
    # Combine existing messages with new ones
    all_messages = messages + new_messages
    
    try:
        # Get LLM response
        response = llm_with_tools.invoke(all_messages)
        
        # Return messages for tool execution or content
        return {"messages": [response]}
    
    except Exception as e:
        logger.error(f"Tutorial agent error: {e}")
        return {
            "messages": [AIMessage(content=f"Error: {str(e)}")],
            "errors": state.get("errors", []) + [f"Agent error: {str(e)}"],
        }


def should_continue(state: AgentState) -> Literal["tools", "generate", "end"]:
    """Decide whether to call tools, generate content, or end."""
    messages = state.get("messages", [])
    if not messages:
        return "end"
    
    last_message = messages[-1]
    
    # Check if LLM wants to call tools
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    
    # Check if we're done
    progress = state.get("progress", 0)
    if progress >= 100:
        return "end"
    
    # Check for too many errors
    errors = state.get("errors", [])
    if len(errors) > 3:
        return "end"
    
    # If LLM generated text (no tool calls), we need to generate content
    if isinstance(last_message, AIMessage) and not hasattr(last_message, "tool_calls"):
        tutorial_content = state.get("tutorial_content", {})
        if not tutorial_content:
            return "generate"
    
    # Otherwise, continue with agent
    return "end" if progress >= 100 else "tools"


def update_state_from_tools(state: AgentState) -> AgentState:
    """Update state after tool execution based on tool results."""
    messages = state.get("messages", [])
    
    # Find the last tool message (ToolMessage)
    for i in range(len(messages) - 1, -1, -1):
        msg = messages[i]
        if isinstance(msg, ToolMessage):
            # Find the corresponding tool call
            tool_call_id = msg.tool_call_id
            for j in range(i - 1, -1, -1):
                prev_msg = messages[j]
                if hasattr(prev_msg, "tool_calls"):
                    for tool_call in prev_msg.tool_calls:
                        if tool_call.get("id") == tool_call_id:
                            tool_name = tool_call.get("name", "")
                            
                            # Parse tool result
                            try:
                                result = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
                                
                                if tool_name == "search_github_repositories":
                                    if isinstance(result, list):
                                        state["repositories"] = result
                                        state["progress"] = 10
                                        state["current_step"] = "analyzing"
                                        logger.info(f"Updated: Found {len(result)} repositories")
                                
                                elif tool_name == "analyze_repository_structure":
                                    if isinstance(result, dict) and "full_name" in result:
                                        # Add to analyzed_repos
                                        repo_name = result["full_name"]
                                        # Find matching repo
                                        matching_repo = next(
                                            (r for r in state.get("repositories", []) if r.get("full_name") == repo_name),
                                            None
                                        )
                                        if matching_repo:
                                            analyzed = {
                                                "repo": matching_repo,
                                                "structure": result,
                                            }
                                            if "analyzed_repos" not in state:
                                                state["analyzed_repos"] = []
                                            state["analyzed_repos"].append(analyzed)
                                            # Update progress
                                            total_repos = len(state.get("repositories", []))
                                            analyzed_count = len(state["analyzed_repos"])
                                            state["progress"] = 10 + int((analyzed_count / total_repos) * 30) if total_repos > 0 else 40
                                            logger.info(f"Updated: Analyzed {analyzed_count}/{total_repos} repositories")
                                
                                elif tool_name == "get_repository_code_samples":
                                    # Add code samples to the last analyzed repo
                                    if state.get("analyzed_repos") and isinstance(result, dict):
                                        state["analyzed_repos"][-1]["code_samples"] = result
                                
                                elif tool_name == "synthesize_patterns":
                                    if isinstance(result, dict):
                                        state["patterns"] = result.get("patterns", [])
                                        state["best_practices"] = result.get("best_practices", [])
                                        state["architecture"] = {
                                            "common_files": result.get("common_files", []),
                                            "common_topics": result.get("common_topics", []),
                                        }
                                        state["progress"] = 60
                                        state["current_step"] = "generating"
                                        logger.info(f"Updated: Synthesized patterns")
                                
                                elif tool_name == "calculate_quality_score":
                                    if isinstance(result, (int, float)):
                                        state["quality_score"] = float(result)
                                        state["progress"] = 100
                                        state["current_step"] = "completed"
                                        logger.info(f"Updated: Quality score = {result}")
                            
                            except Exception as e:
                                logger.warning(f"Error parsing tool result: {e}")
                            
                            break
                    break
            break
    
    return state


def generate_content(state: AgentState) -> dict:
    """Generate tutorial content using LLM (no tools)."""
    technology = state["technology"]
    analyzed_repos = state.get("analyzed_repos", [])
    patterns = state.get("patterns", [])
    best_practices = state.get("best_practices", [])
    architecture = state.get("architecture", {})
    
    # Build context from analyzed repos
    context = f"Based on analysis of {len(analyzed_repos)} production repositories:\n\n"
    
    for repo_data in analyzed_repos[:3]:  # Limit context
        repo = repo_data.get("repo", {})
        structure = repo_data.get("structure", {})
        context += f"- {repo.get('full_name', 'unknown')}: {structure.get('description', '')}\n"
    
    if best_practices:
        context += f"\nBest Practices:\n" + "\n".join(best_practices[:5]) + "\n"
    
    prompt = f"""Generate a comprehensive tutorial for {technology}.

{context}

Create these sections with detailed, production-focused content:
1. Introduction - Overview and key concepts
2. Getting Started - Setup and installation guide
3. Architecture Patterns - Common patterns from production repos
4. Best Practices - Industry best practices
5. Code Examples - Working code examples
6. Deployment - Production deployment guide

Make it practical and actionable."""
    
    try:
        response = llm.invoke(prompt)
        
        # Structure the content
        tutorial_content = {
            "title": f"Complete {technology} Tutorial: Production Best Practices",
            "sections": [
                {
                    "title": "Introduction",
                    "content": response.content,
                }
            ],
            "full_content": response.content,
            "repositories_analyzed": [
                {
                    "name": repo_data.get("repo", {}).get("full_name", "unknown"),
                    "stars": repo_data.get("repo", {}).get("stars", 0),
                    "url": repo_data.get("repo", {}).get("url", ""),
                }
                for repo_data in analyzed_repos
            ],
        }
        
        return {
            "tutorial_content": tutorial_content,
            "progress": 90,
            "current_step": "quality_check",
        }
        
    except Exception as e:
        logger.error(f"Content generation error: {e}")
        return {
            "errors": state.get("errors", []) + [f"Content generation failed: {str(e)}"],
        }


# Build the graph
def create_tutorial_graph():
    """Create the LangGraph workflow with single agent and tools."""
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node("agent", tutorial_agent)
    workflow.add_node("tools", tool_node)
    workflow.add_node("update_state", update_state_from_tools)
    workflow.add_node("generate", generate_content)
    
    # Set entry point
    workflow.set_entry_point("agent")
    
    # Add conditional edges from agent
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            "generate": "generate",
            "end": END,
        }
    )
    
    # After tools, update state and loop back to agent
    workflow.add_edge("tools", "update_state")
    workflow.add_edge("update_state", "agent")
    
    # After content generation, loop back to agent for quality check
    workflow.add_edge("generate", "agent")
    
    return workflow.compile()


# Create graph instance
tutorial_graph = create_tutorial_graph()
