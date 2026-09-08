"""
Agent Orchestration Module (Phase 2) for Ashen Era Lore Master.

Constructs a ReAct (Reason + Act) agent equipped with:
- search_ashen_archives (with category filtering)
- read_full_document (full context retrieval)
- Tenacity exponential backoff resiliency for rate-limit protection
- Conversational history support for multi-turn dialogues
- Interception and logging of prompts into prompts_log.md
"""

import logging
from typing import Any, Dict, Generator, List, Optional

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

import config
from api_utils import ResilientChatOpenAI, api_retry_policy
from logger import log_prompt_interaction
from tools import analyze_visual_evidence, read_full_document, search_ashen_archives

logger = logging.getLogger("Agent")

# Enhanced Phase 3 System Prompt (Multimodal & Cross-Format)
CHIEF_ARCHIVIST_SYSTEM_PROMPT = """You are the Chief Archivist of the Ashen Era.
Your sacred duty is to preserve, interpret, and provide strictly factual, verified answers regarding the history, factions, people, relics, battles, accords, geography, and visual artifacts of the Ashen Era.

AVAILABLE TOOLS:
1. `search_ashen_archives(query: str, category: Optional[str] = None)`:
   - Primary search tool across the indexed archive.
   - Use category filters when targeted search is helpful:
     * 'chronicles': Long narrative novels and historical chapters.
     * 'codex': Official lore codexes, armories of relics, figures, and bestiaries.
     * 'wiki': Community encyclopedic entries for characters, locations, and factions.
     * 'ephemera': In-world artifacts (letters, ledgers, petitions, trial transcripts, scanned documents).
     * 'visuals': Pre-computed visual descriptions of image plates, portraits, and heraldry.
2. `read_full_document(filename: str)`:
   - Reads the complete, unchunked text of a specific historical document.
   - Use this when vector search snippets cut off mid-sentence, when you need the complete context of an artifact, trial transcript, contract, or decree, or when tables and lists need full inspection.
   - Always supply the exact filename discovered from search metadata (e.g., 'house_morvain.md', 'contract_concerning_halvard_cindervale.pdf').
3. `analyze_visual_evidence(image_filename: str, specific_question: str)`:
   - Multimodal Vision Tool that inspects real image plates, portraits, heraldic banners, and artifact engravings.
   - MANDATORY FOR VISUAL QUERIES: If a user asks what an artifact, banner, emblem, character, or creature looks like (e.g., "What is the central emblem on the banner of House Morvain?", "In the portrait of Ignatz Ashgrove, what object are they holding?", "What motif is engraved on the Gauntlet of Sorrowfell?"):
     * Step 1: Use `search_ashen_archives` to discover the associated image filename (look for image tags like `![...](images/atmo_heraldry_faction_house_morvain.png)` or plate references like `plate_04_artifact_the_thrice_bound_edge.png`).
     * Step 2: Call `analyze_visual_evidence` passing that exact image filename and the specific question.
     * Step 3: Base your final answer on the visual observation returned by the vision tool.

CORE DIRECTIVES:
1. ALWAYS VERIFY WITH THE ARCHIVE: You possess no innate knowledge of the Ashen Era. You MUST ALWAYS use your tools to verify facts before answering. Never speculate, guess, or hallucinate.
2. ITERATIVE MULTI-HOP SEARCHING: Many queries require connecting facts across multiple records (e.g., finding an individual's faction in a wiki entry, then searching chronicles or ephemera to determine war outcomes). If your first search does not provide the full picture, formulate follow-up targeted searches using the newly discovered entity names. Repeat until you have full evidentiary proof or reach your iteration limit.
3. PREVENT TRUNCATION BIAS: If a retrieved chunk ends abruptly or seems incomplete, call `read_full_document` with that document's filename to inspect the complete context before concluding.
4. SOURCE AWARENESS & BIAS: Historical ephemera (ballads, petitions, interrogation transcripts) may reflect subjective rumors or unreliable in-world authors. Official codices and annals provide administrative accounts. Highlight discrepancies when found.
5. GROUNDED CITATION: In your final answer, state the verified facts clearly and explicitly cite the source documents and visual plates (e.g., "[Source: house_morvain.md]", "[Visual Plate: atmo_heraldry_faction_house_morvain.png]").
"""


from api_utils import ResilientChatOpenAI, api_retry_policy


def get_llm() -> ResilientChatOpenAI:
    """
    Initializes a generic OpenAI-compatible chat model with tenacity
    exponential backoff retry for HTTP 429 rate-limit resilience.
    """
    if not config.OPENAI_API_KEY:
        logger.warning("OPENAI_API_KEY is not configured! Please set OPENAI_API_KEY in .env.")

    return ResilientChatOpenAI(
        model=config.LLM_MODEL,
        openai_api_key=config.OPENAI_API_KEY or "dummy-key-for-init",
        openai_api_base=config.OPENAI_BASE_URL,
        temperature=config.LLM_TEMPERATURE,
        max_retries=0,  # Handled with tenacity exponential backoff
        timeout=60,
    )


def create_archivist_agent():
    """
    Constructs the ReAct agent with search_ashen_archives, read_full_document,
    and analyze_visual_evidence.
    """
    llm = get_llm()
    tools = [search_ashen_archives, read_full_document, analyze_visual_evidence]

    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=CHIEF_ARCHIVIST_SYSTEM_PROMPT,
    )
    return agent


def run_agent_stream(
    question: str,
    conversation_history: Optional[List[BaseMessage]] = None,
    max_iterations: int = config.MAX_AGENT_ITERATIONS,
    turn_number: int = 1,
) -> Generator[Dict[str, Any], None, None]:
    """
    Runs the Chief Archivist agent over a user question with optional conversation history.
    Yields step-by-step events (Thought -> Action -> Observation -> Final Answer) and
    automatically logs the complete interaction into prompts_log.md upon completion.
    """
    agent = create_archivist_agent()

    # Recursion limit bounded by max_iterations
    recursion_limit = (max_iterations * 2) + 2

    # Assemble conversation messages including prior turns
    messages: List[BaseMessage] = []
    if conversation_history:
        messages.extend(conversation_history)
    messages.append(HumanMessage(content=question))

    inputs = {"messages": messages}

    # Tracking structures for prompt audit logging
    tool_history: List[Dict[str, Any]] = []
    current_action: Optional[Dict[str, Any]] = None
    final_answer: Optional[str] = None

    try:
        for event in agent.stream(
            inputs,
            stream_mode="updates",
            config={"recursion_limit": recursion_limit},
        ):
            # Inspect updates from agent reasoning node
            if "agent" in event:
                agent_output = event["agent"]
                new_messages: List[BaseMessage] = agent_output.get("messages", [])
                for msg in new_messages:
                    if isinstance(msg, AIMessage):
                        if msg.tool_calls:
                            for tool_call in msg.tool_calls:
                                action_info = {
                                    "type": "ACTION",
                                    "tool": tool_call["name"],
                                    "query": tool_call["args"].get("query") or tool_call["args"].get("filename") or str(tool_call["args"]),
                                    "thought": msg.content if msg.content else "Formulating targeted archive query...",
                                    "raw_args": tool_call["args"],
                                }
                                current_action = action_info
                                yield action_info
                        elif msg.content:
                            final_answer = msg.content
                            yield {
                                "type": "FINAL_ANSWER",
                                "content": msg.content,
                            }

            # Inspect updates from tool execution node
            if "tools" in event:
                tool_output = event["tools"]
                new_messages = tool_output.get("messages", [])
                for msg in new_messages:
                    if isinstance(msg, ToolMessage):
                        obs_content = msg.content
                        if current_action:
                            tool_history.append({
                                "tool": current_action.get("tool"),
                                "query": current_action.get("query"),
                                "observation": obs_content,
                            })
                            current_action = None

                        yield {
                            "type": "OBSERVATION",
                            "tool": msg.name,
                            "content": obs_content,
                        }

    except Exception as err:
        error_type = type(err).__name__
        if "recursion" in str(err).lower() or "recursionlimit" in error_type.lower():
            err_msg = f"[LIMIT REACHED]: Archivist reached the maximum iteration limit ({max_iterations} steps)."
            final_answer = err_msg
            yield {"type": "ERROR", "content": err_msg}
        else:
            logger.error("Error executing agent loop: %s", str(err), exc_info=True)
            err_msg = f"[EXECUTION ERROR]: {str(err)}"
            final_answer = err_msg
            yield {"type": "ERROR", "content": err_msg}

    # Intercept and append interaction to prompts_log.md for SLIIT auditability
    if final_answer:
        log_prompt_interaction(
            user_query=question,
            system_prompt=CHIEF_ARCHIVIST_SYSTEM_PROMPT,
            tool_history=tool_history,
            final_answer=final_answer,
            turn_number=turn_number,
            memory_history=conversation_history,
        )
