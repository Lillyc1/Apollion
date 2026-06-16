"""
Lyanna — CLI entry point.

Usage:
    python -m lyanna.main                         # interactive mode
    python -m lyanna.main goal "Build a sorting algorithm"
    python -m lyanna.main chat "Who are you?"
    python -m lyanna.main status
"""
from __future__ import annotations
import argparse
import os
import sys
from pathlib import Path

# Ensure the project root is on sys.path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass

from lyanna.core.agent import LyannaAgent
from lyanna.core.config import get_config


BANNER = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   L Y A N N A  —  Self-Improving AI Agent                   ║
║   Memory · Reflection · Auto-Evolution                       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
"""


def interactive_mode(agent: LyannaAgent):
    """Full interactive REPL."""
    print(BANNER)
    print("Commands:")
    print("  goal <title>    — give Lyanna a new goal to pursue")
    print("  status          — show Lyanna's current state")
    print("  memories        — show recent memories")
    print("  frontier        — show frontier (unknown) knowledge")
    print("  quit / exit     — exit")
    print("  <anything else> — chat with Lyanna\n")

    while True:
        try:
            user_input = input("You › ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[Lyanna: Session ended. Memories persisted.]")
            break

        if not user_input:
            continue

        lower = user_input.lower()

        if lower in ("quit", "exit", "q"):
            print("[Lyanna: Goodbye. I will remember this session.]")
            break

        elif lower == "status":
            s = agent.status()
            print("\n[LYANNA STATUS]")
            for k, v in s.items():
                print(f"  {k}: {v}")
            print()

        elif lower == "memories":
            memories = agent._store.get_recent(10)
            print(f"\n[RECENT MEMORIES — {len(memories)} shown]")
            for m in memories:
                print(f"  [{m.type.value}|{m.salience:.2f}] {m.content[:120]}")
            print()

        elif lower == "frontier":
            frontier = agent.semantic.get_frontier_knowledge()
            print(f"\n[FRONTIER KNOWLEDGE — {len(frontier)} entries]")
            for m in frontier[:5]:
                print(f"  • {m.content[:200]}")
            print()

        elif lower.startswith("goal "):
            title = user_input[5:].strip()
            if not title:
                print("[Error: provide a goal title]")
                continue
            desc = input("Description (Enter to skip): ").strip() or title
            criteria = input("Success criteria (Enter to skip): ").strip() or f"Complete: {title}"
            goal = agent.receive_goal(title=title, description=desc, success_criteria=criteria)
            print(f"\n[Goal created: {goal.id[:8]}]\n")
            goal = agent.pursue(goal)
            print(f"\n[Final status: {goal.status.value} | Progress: {goal.progress:.0%}]\n")

        else:
            print(f"\nLyanna › ", end="", flush=True)
            response = agent.chat(user_input)
            print(response)
            print()


def main():
    parser = argparse.ArgumentParser(description="Lyanna — Self-Improving AI Agent")
    subparsers = parser.add_subparsers(dest="command")

    # goal command
    goal_parser = subparsers.add_parser("goal", help="Give Lyanna a goal")
    goal_parser.add_argument("title", help="Goal title")
    goal_parser.add_argument("--desc", default="", help="Description")
    goal_parser.add_argument("--criteria", default="", help="Success criteria")
    goal_parser.add_argument("--priority", type=int, default=5)
    goal_parser.add_argument("--max-iter", type=int, default=None)

    # chat command
    chat_parser = subparsers.add_parser("chat", help="Chat with Lyanna")
    chat_parser.add_argument("message", help="Message to send")

    # status command
    subparsers.add_parser("status", help="Show Lyanna's status")

    args = parser.parse_args()

    config = get_config()

    if not config.anthropic_api_key:
        print("[ERROR] ANTHROPIC_API_KEY is not set.")
        print("Please set it in your environment or in a .env file at the project root.")
        print("Example: export ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)

    agent = LyannaAgent(config=config)

    if args.command == "goal":
        goal = agent.receive_goal(
            title=args.title,
            description=args.desc or args.title,
            success_criteria=args.criteria or f"Complete: {args.title}",
            priority=args.priority,
        )
        goal = agent.pursue(goal, max_iterations=args.max_iter)
        print(f"\nResult: {goal.status.value} | Progress: {goal.progress:.0%}")

    elif args.command == "chat":
        response = agent.chat(args.message)
        print(f"Lyanna › {response}")

    elif args.command == "status":
        s = agent.status()
        print("[LYANNA STATUS]")
        for k, v in s.items():
            print(f"  {k}: {v}")

    else:
        interactive_mode(agent)


if __name__ == "__main__":
    main()
