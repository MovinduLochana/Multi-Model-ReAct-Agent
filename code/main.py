"""
Execution Module (Phase 2) for Ashen Era Lore Master.

Provides an enhanced terminal/CLI interface to interact with the Chief Archivist ReAct Agent.
Features:
- Real-time streaming of intermediate reasoning steps (Thought -> Action -> Observation)
- Conversational Memory tracking for natural follow-up questions
- Automatic logging of prompts and reasoning chains to prompts_log.md
- Full backward compatibility with Phase 1
"""

import sys
import os
import argparse
from typing import Optional

# Ensure current directory is on python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True, encoding="utf-8")

import config
from agent import run_agent_stream
from logger import ConversationMemoryTracker, LOG_FILE_PATH


class Colors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    UNDERLINE = "\033[4m"
    DIM = "\033[2m"
    RESET = "\033[0m"


def print_banner():
    """Prints the application banner and current configuration."""
    from graph_builder import get_knowledge_graph
    kg = get_knowledge_graph()
    num_nodes = kg.graph.number_of_nodes()
    num_edges = kg.graph.number_of_edges()

    print(f"{Colors.BOLD}{Colors.CYAN}")
    print("=" * 70)
    print("      ASHEN ERA LORE MASTER — CHIEF ARCHIVIST (PHASE 4: PRODUCTION)")
    print("                SLIIT Codefest 2026 AI Challenge")
    print("=" * 70)
    print(f"{Colors.RESET}")
    print(f" {Colors.BOLD}LLM Model:{Colors.RESET}    {config.LLM_MODEL} ({config.OPENAI_BASE_URL})")
    print(f" {Colors.BOLD}Vision Model:{Colors.RESET} {config.VISION_MODEL}")
    print(f" {Colors.BOLD}Embeddings:{Colors.RESET}   {config.EMBEDDING_MODEL} (Provider: {config.EMBEDDING_PROVIDER})")
    print(f" {Colors.BOLD}Vector DB:{Colors.RESET}    ChromaDB ('{config.CHROMA_COLLECTION_NAME}' | Cloud: {config.is_chroma_cloud()})")
    print(f" {Colors.BOLD}Graph KG:{Colors.RESET}     {num_nodes} entities | {num_edges} relations (NetworkX)")
    print(f" {Colors.BOLD}Tools:{Colors.RESET}        traverse_knowledge_graph, search_ashen_archives,")
    print(f"               read_full_document, analyze_visual_evidence")
    print(f" {Colors.BOLD}Audit Log:{Colors.RESET}    {LOG_FILE_PATH.name}")
    print(f" {Colors.BOLD}Resiliency:{Colors.RESET}   Tenacity exponential backoff (max 5 retries)")
    print("-" * 70)



def format_observation(text: str, max_chars: int = 500) -> str:
    """Formats and truncates raw observations for clean CLI presentation."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[:max_chars] + f"\n{Colors.DIM}... [truncated {len(cleaned) - max_chars} characters] ...{Colors.RESET}"


def process_question(
    question: str,
    memory_tracker: Optional[ConversationMemoryTracker] = None,
    turn_number: int = 1,
) -> Optional[str]:
    """
    Executes the agent stream for a given question and displays
    intermediate Thought -> Action -> Observation steps.
    """
    print(f"\n{Colors.BOLD}{Colors.YELLOW}[Archivist Consulting Lore]...{Colors.RESET}\n")

    iteration = 1
    final_answer: Optional[str] = None
    conv_history = memory_tracker.get_history() if memory_tracker else None

    for step in run_agent_stream(
        question=question,
        conversation_history=conv_history,
        turn_number=turn_number,
    ):
        step_type = step.get("type")

        if step_type == "ACTION":
            thought = step.get("thought", "")
            tool = step.get("tool", "")
            query = step.get("query", "")

            print(f"{Colors.BOLD}{Colors.BLUE}[Iteration {iteration} - THOUGHT]{Colors.RESET}")
            if thought and thought != "Formulating targeted archive query...":
                print(f"{thought}\n")

            print(f"{Colors.BOLD}{Colors.CYAN}[ACTION]{Colors.RESET} {Colors.BOLD}{tool}{Colors.RESET}")
            print(f"  Target: \"{query}\"\n")

        elif step_type == "OBSERVATION":
            content = step.get("content", "")
            print(f"{Colors.BOLD}{Colors.YELLOW}[OBSERVATION]{Colors.RESET}")
            print(f"{format_observation(content)}\n")
            print("-" * 50)
            iteration += 1

        elif step_type == "FINAL_ANSWER":
            final_answer = step.get("content", "")

        elif step_type == "ERROR":
            print(f"{Colors.BOLD}{Colors.RED}{step.get('content')}{Colors.RESET}\n")

    print(f"{Colors.BOLD}{Colors.GREEN}{'=' * 20} FINAL ARCHIVIST ANSWER {'=' * 20}{Colors.RESET}\n")
    if final_answer:
        print(final_answer.strip())
        if memory_tracker:
            memory_tracker.add_user_message(question)
            memory_tracker.add_ai_message(final_answer)
    else:
        print(f"{Colors.RED}The Archivist was unable to synthesize a final conclusion.{Colors.RESET}")
    print(f"\n{Colors.BOLD}{Colors.GREEN}{'=' * 64}{Colors.RESET}\n")

    return final_answer


def start_cli():
    """Runs the interactive Read-Eval-Print Loop with conversational memory."""
    print_banner()

    if not config.OPENAI_API_KEY:
        print(
            f"{Colors.RED}{Colors.BOLD}WARNING:{Colors.RESET} OPENAI_API_KEY is not set.\n"
            f"Please configure OPENAI_API_KEY in 'code/.env' before running queries.\n"
        )

    print("Type your lore question below.")
    print("Commands: 'clear' to reset conversation memory | 'exit' or 'q' to quit.\n")

    memory_tracker = ConversationMemoryTracker(max_history_turns=5)
    turn = 1

    while True:
        try:
            prompt_str = f"{Colors.BOLD}Ashen Archivist [Turn {turn}] > {Colors.RESET}"
            user_input = input(prompt_str).strip()

            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit", "q"):
                print(f"\n{Colors.CYAN}Chief Archivist departs. Lore preserved.{Colors.RESET}")
                break

            if user_input.lower() in ("clear", "/clear"):
                memory_tracker.clear()
                turn = 1
                print(f"\n{Colors.YELLOW}[Memory Cleared]: Prior conversation context wiped.{Colors.RESET}\n")
                continue

            process_question(user_input, memory_tracker=memory_tracker, turn_number=turn)
            turn += 1

        except (KeyboardInterrupt, EOFError):
            print(f"\n\n{Colors.CYAN}Chief Archivist departs. Lore preserved.{Colors.RESET}")
            break
        except Exception as e:
            print(f"\n{Colors.RED}[CLI ERROR]: {str(e)}{Colors.RESET}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ashen Era Lore Master CLI (Phase 2)")
    parser.add_argument(
        "--query",
        type=str,
        help="Run a single question non-interactively and exit.",
    )

    args = parser.parse_args()

    if args.query:
        print_banner()
        process_question(args.query)
    else:
        start_cli()
