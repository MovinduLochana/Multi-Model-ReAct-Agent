"""
State Tracking & Human-AI Collaboration Logging Module (logger.py).

Fulfills SLIIT Codefest 2026 AI disclosure and auditability requirements:
1. Intercepts and appends the complete synthesized prompt, tool contexts, and final answers
   into 'prompts_log.md'.
2. Provides conversational memory tracking across CLI turns so users can ask follow-up questions
   without losing prior search context.
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

import config

LOG_FILE_PATH = config.BASE_DIR / "prompts_log.md"


class ConversationMemoryTracker:
    """
    Manages conversational memory across multiple turns in the CLI.
    Enables context retention for follow-up questions.
    """

    def __init__(self, max_history_turns: int = 5):
        self.max_history_turns = max_history_turns
        self.history: List[BaseMessage] = []

    def add_user_message(self, message: str):
        """Records a human query in conversational memory."""
        self.history.append(HumanMessage(content=message))
        self._trim_history()

    def add_ai_message(self, message: str):
        """Records an agent response in conversational memory."""
        self.history.append(AIMessage(content=message))
        self._trim_history()

    def get_history(self) -> List[BaseMessage]:
        """Returns the conversation message history for the agent state."""
        return list(self.history)

    def _trim_history(self):
        """Ensures memory remains bounded to prevent token bloat."""
        max_messages = self.max_history_turns * 2
        if len(self.history) > max_messages:
            self.history = self.history[-max_messages:]

    def clear(self):
        """Resets conversational memory."""
        self.history.clear()


def log_prompt_interaction(
    user_query: str,
    system_prompt: str,
    tool_history: List[Dict[str, Any]],
    final_answer: str,
    turn_number: int = 1,
    memory_history: Optional[List[BaseMessage]] = None,
    log_file: Optional[Path] = None,
):
    """
    Intercepts the final synthesized prompt (System Prompt + User Query + Tool Context)
    and appends it to 'prompts_log.md' for hackathon evaluation and AI disclosure compliance.
    """
    target_file = log_file or LOG_FILE_PATH
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Format tool interactions and observations
    tool_blocks: List[str] = []
    if tool_history:
        for idx, item in enumerate(tool_history, 1):
            tool_name = item.get("tool", "unknown_tool")
            tool_query = item.get("query", "")
            observation = item.get("observation", "")
            # Truncate observation for readable markdown audit
            truncated_obs = observation[:600] + "..." if len(observation) > 600 else observation

            block = (
                f"#### Step {idx}: Action `{tool_name}`\n"
                f"- **Input / Query**: `{tool_query}`\n"
                f"- **Observation Summary**:\n```text\n{truncated_obs}\n```\n"
            )
            tool_blocks.append(block)
    else:
        tool_blocks.append("_No tool actions recorded during this turn._\n")

    tool_context_str = "\n".join(tool_blocks)

    # Format conversational context if present
    prior_context_str = ""
    if memory_history and len(memory_history) > 1:
        history_lines = []
        for msg in memory_history[:-1]:
            role = "User" if isinstance(msg, HumanMessage) else "Archivist"
            snippet = msg.content[:150] + ("..." if len(msg.content) > 150 else "")
            history_lines.append(f"- **{role}**: {snippet}")
        prior_context_str = "### Conversational Memory (Prior Turns)\n" + "\n".join(history_lines) + "\n\n"

    entry = f"""
## [Turn {turn_number}] — {timestamp}

### User Question
> {user_query}

{prior_context_str}### System Prompt (Chief Archivist Directives)
<details>
<summary>Click to expand system prompt</summary>

```text
{system_prompt.strip()}
```

</details>

### Tool Invocations & Archive Observations
{tool_context_str}
### Final Synthesized Answer
{final_answer.strip()}

---
"""

    try:
        # Create log header if file does not yet exist
        if not target_file.exists():
            header = (
                "# Ashen Era Lore Master — Prompt & Reasoning Audit Log\n"
                "**Competition Track**: SLIIT Codefest 2026\n"
                "**Purpose**: Human-AI Collaboration Transparency & State Tracking\n\n"
                "---\n"
            )
            with open(target_file, "w", encoding="utf-8") as f:
                f.write(header)

        with open(target_file, "a", encoding="utf-8") as f:
            f.write(entry)

    except Exception as e:
        # Failsafe: logging failure must never crash the primary agent loop
        print(f"[LOGGER WARNING]: Failed to write to {target_file.name}: {e}")
