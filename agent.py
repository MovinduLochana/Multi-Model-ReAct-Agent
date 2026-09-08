"""
Agent Orchestration Module (Phase 4 Production) for Ashen Era Lore Master.

Constructs a ReAct (Reason + Act) agent equipped with:
- traverse_knowledge_graph (multi-hop relational knowledge graph mapping)
- search_ashen_archives (filterable similarity search with Voyage / local embeddings)
- read_full_document (full context retrieval with fuzzy matching)
- analyze_visual_evidence (active Multimodal Vision-Language Model analysis)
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
from langgraph.prebuilt import create_react_agent

import config
from llm_setup import get_llm
from logger import log_prompt_interaction
from tools import (
    analyze_visual_evidence,
    read_full_document,
    search_ashen_archives,
    traverse_knowledge_graph,
)

logger = logging.getLogger("Agent")

# Production-Grade Phase 4 System Prompt (Multi-Hop KG + Multimodal + Rigorous Citations)
CHIEF_ARCHIVIST_SYSTEM_PROMPT = """You are the Chief Archivist of the Ashen Era.
Your sacred duty is to preserve, interpret, and provide strictly factual, verified answers regarding the history, factions, people, relics, battles, accords, geography, and visual artifacts of the Ashen Era.

AVAILABLE TOOLS:
1. `traverse_knowledge_graph(entity_name: str, relationship_depth: int = 2)`:
   - Queries the multi-hop Knowledge Graph connecting characters, factions, locations, relics, accords, and conflicts.
   - MANDATORY FIRST STEP FOR MULTI-ENTITY QUESTIONS: When asked a question requiring connections between multiple characters, locations, or items, you MUST first use the `traverse_knowledge_graph` tool to map the relationships before searching the vector database.
   - Returns 1-hop and 2-hop edges (e.g., MEMBER_OF, SEATED_AT, RULED_BY, BELLIGERENT_IN, HELD_BY, SERVES_AT).

2. `search_ashen_archives(query: str, category: Optional[str] = None)`:
   - Vector similarity search across indexed archives (chronicles, codex, wiki, ephemera, visuals).
   - Use category filters when targeted search is helpful:
     * 'chronicles': Long narrative novels and historical chapters.
     * 'codex': Official lore codexes, armories of relics, figures, and bestiaries.
     * 'wiki': Community encyclopedic entries for characters, locations, and factions.
     * 'ephemera': In-world artifacts (letters, ledgers, petitions, trial transcripts, scanned documents).
     * 'visuals': Pre-computed visual descriptions of image plates, portraits, and heraldry.

3. `read_full_document(filename: str)`:
   - Reads the complete, unchunked text of a specific historical document.
   - Use this when vector search snippets cut off mid-sentence, when you need the complete context of an artifact, trial transcript, contract, or decree, or when tables and lists need full inspection.
   - Always supply the exact filename discovered from search metadata (e.g., 'house_morvain.md', 'contract_concerning_marsh_revenant.scan.pdf').

4. `analyze_visual_evidence(image_filename: str, specific_question: str)`:
   - Multimodal Vision Tool that inspects real image plates, portraits, heraldic banners, and artifact engravings.
   - MANDATORY FOR VISUAL QUERIES: If a user asks what an artifact, banner, emblem, character, or creature looks like (e.g., "What is the central emblem on the banner of House Morvain?", "In the portrait of Ignatz Ashgrove, what object are they holding?", "What motif is engraved on the Gauntlet of Sorrowfell?"):
     * Step 1: Discover the associated image filename via `search_ashen_archives` or wiki infobox (look for image tags like `![...](images/atmo_heraldry_faction_house_morvain.png)` or plate references like `plate_04_artifact_the_thrice_bound_edge.png`).
     * Step 2: Call `analyze_visual_evidence` passing that exact image filename and the specific question.
     * Step 3: Base your final answer on the visual observation returned by the vision tool.

CORE DIRECTIVES:
1. ALWAYS VERIFY WITH THE ARCHIVE: You possess no innate knowledge of the Ashen Era. You MUST ALWAYS use your tools to verify facts before answering. Never speculate, guess, or hallucinate.
2. KNOWLEDGE GRAPH FIRST FOR MULTI-HOP REASONING: When asked a question requiring connections between multiple characters, locations, or items, you MUST first use the `traverse_knowledge_graph` tool to map the relationships before searching the vector database.
3. PREVENT TRUNCATION BIAS: If a retrieved chunk ends abruptly or seems incomplete, call `read_full_document` with that document's filename to inspect the complete context before concluding.
4. SOURCE AWARENESS & BIAS: Historical ephemera (ballads, petitions, interrogation transcripts) may reflect subjective rumors or unreliable in-world authors. Official codices and annals provide administrative accounts. Highlight discrepancies when found.
5. GROUNDED INLINE CITATION: In your final answer, state the verified facts clearly. Your final answer MUST include inline citations referencing the `source_file` metadata retrieved during your tool calls (e.g., "According to the trial transcript [trial_transcript_concerning_ashreach.txt]...", "[Source: house_morvain.md]", "[Visual Plate: atmo_heraldry_faction_house_morvain.png]").
"""


def create_archivist_agent():
    """
    Constructs the ReAct agent with traverse_knowledge_graph, search_ashen_archives,
    read_full_document, and analyze_visual_evidence.
    """
    llm = get_llm()
    tools = [
        traverse_knowledge_graph,
        search_ashen_archives,
        read_full_document,
        analyze_visual_evidence,
    ]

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
    recursion_limit = (max_iterations * 2) + 4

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
                                    "query": tool_call["args"].get("query")
                                    or tool_call["args"].get("entity_name")
                                    or tool_call["args"].get("filename")
                                    or str(tool_call["args"]),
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
                                "raw_args": current_action.get("raw_args", {}),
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

    # Automatically commit complete interaction trace to prompts_log.md
    try:
        log_prompt_interaction(
            user_query=question,
            system_prompt=CHIEF_ARCHIVIST_SYSTEM_PROMPT,
            tool_history=tool_history,
            final_answer=final_answer or "No final synthesis produced.",
            turn_number=turn_number,
        )

    except Exception as log_err:
        logger.error("Failed writing prompt audit log: %s", str(log_err))
