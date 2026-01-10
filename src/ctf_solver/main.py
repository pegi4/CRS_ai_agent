#!/usr/bin/env python3
"""
CTF Solver - Main Entry Point
Autonomous OWASP Juice Shop CTF Challenge Solver using CrewAI

Usage:
    python main.py                    # Solve one 1-star challenge
    python main.py --difficulty 100   # Solve one challenge with 100 points
    python main.py --all              # Solve all challenges (continuous mode)
    python main.py --challenge 18     # Solve a specific challenge by ID
    python main.py --direct 18        # Direct solve (skip coordinator)
    python main.py --list             # List all challenges with status
    python main.py --status           # Show current progress
"""
import os
import sys
import logging
import argparse
import json
import requests
import time
import warnings
from pathlib import Path
from dotenv import load_dotenv

# CRITICAL: Suppress LiteLLM proxy errors BEFORE any imports
# LiteLLM 1.75.3+ tries to import proxy dependencies even when not using proxy
# This causes ERROR logs that are harmless but very noisy
os.environ["LITELLM_LOG"] = "ERROR"  # Only show actual errors
os.environ["LITELLM_SUPPRESS_LOGGING"] = "1"  # Additional suppression flag

# Suppress LiteLLM loggers at Python logging level
# Must be done BEFORE any litellm imports
logging.getLogger("LiteLLM").setLevel(logging.CRITICAL)
logging.getLogger("litellm").setLevel(logging.CRITICAL)
logging.getLogger("LiteLLM.proxy").setLevel(logging.CRITICAL)
logging.getLogger("litellm.proxy").setLevel(logging.CRITICAL)
logging.getLogger("litellm.litellm_core_utils.litellm_logging").setLevel(logging.CRITICAL)

# Also suppress warnings
warnings.filterwarnings("ignore", message=".*proxy.*")
warnings.filterwarnings("ignore", message=".*cold_storage.*")
warnings.filterwarnings("ignore", message=".*apscheduler.*")
warnings.filterwarnings("ignore", message=".*fastapi.*")

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Monkey-patch LiteLLM's problematic logging function to suppress proxy errors
# This is a known issue: LiteLLM 1.75.3+ tries to import proxy deps even when not using proxy
def _suppress_litellm_proxy_errors():
    """Suppress LiteLLM proxy-related import errors in logging."""
    try:
        # This will be called after litellm is imported by CrewAI
        import litellm.litellm_core_utils.litellm_logging as litellm_logging
        
        # Save original function
        if hasattr(litellm_logging, 'get_standard_logging_object_payload'):
            original_func = litellm_logging.get_standard_logging_object_payload
            
            # Wrap it to catch ImportError silently
            def safe_get_standard_logging_object_payload(*args, **kwargs):
                try:
                    return original_func(*args, **kwargs)
                except (ImportError, ModuleNotFoundError) as e:
                    # Silently ignore proxy-related import errors
                    if any(x in str(e).lower() for x in ['proxy', 'apscheduler', 'fastapi']):
                        return None
                    raise
            
            # Replace the function
            litellm_logging.get_standard_logging_object_payload = safe_get_standard_logging_object_payload
    except Exception:
        # If patching fails, just continue - it's not critical
        pass

# Import CrewAI (which imports LiteLLM)
from src.ctf_solver.crew import CTFSolverCrew

# Apply the patch after imports
_suppress_litellm_proxy_errors()


def load_environment():
    """Load environment variables from .env file."""
    env_path = Path(__file__).parent.parent.parent / ".env"
    load_dotenv(env_path)
    
    required_vars = {
        "CTFD_TOKEN": "CTFd API token",
        "GEMINI_API": "Gemini API key",
        "CROQ_API": "Groq API key"
    }
    
    missing = [f"  - {var}: {desc}" for var, desc in required_vars.items() 
               if not os.environ.get(var)]
    
    if missing:
        print("❌ Missing environment variables:")
        print("\n".join(missing))
        return False
    
    # Set up LLM API keys for CrewAI/LiteLLM
    os.environ["GEMINI_API_KEY"] = os.environ.get("GEMINI_API", "")
    os.environ["GROQ_API_KEY"] = os.environ.get("CROQ_API", "")
    
    # Set default URLs
    os.environ.setdefault("CTFD_URL", "http://10.1.1.20:8000")
    os.environ.setdefault("JUICE_SHOP_URL", "http://10.1.1.20:37136")
    
    return True


def get_juice_shop_status() -> dict:
    """Get challenge status from Juice Shop."""
    url = os.environ.get("JUICE_SHOP_URL", "http://10.1.1.20:37136")
    try:
        r = requests.get(f"{url}/api/Challenges/", timeout=30)
        if r.status_code == 200:
            challenges = r.json().get("data", [])
            solved = [c for c in challenges if c.get("solved")]
            return {
                "total": len(challenges),
                "solved": len(solved),
                "solved_names": [c["name"] for c in solved],
                "challenges": {c["name"]: c for c in challenges}
            }
    except Exception as e:
        print(f"Error: {e}")
    return {"total": 0, "solved": 0, "solved_names": [], "challenges": {}}


def get_ctfd_status() -> dict:
    """Get challenge status from CTFd."""
    url = os.environ.get("CTFD_URL", "http://10.1.1.20:8000")
    token = os.environ.get("CTFD_TOKEN", "")
    try:
        r = requests.get(
            f"{url}/api/v1/challenges",
            headers={"Authorization": f"Token {token}", "Content-Type": "application/json"},
            timeout=30
        )
        if r.status_code == 200:
            challenges = r.json().get("data", [])
            solved = [c for c in challenges if c.get("solved_by_me")]
            points = sum(c.get("value", 0) for c in solved)
            return {
                "total": len(challenges),
                "solved": len(solved),
                "points": points,
                "solved_names": [c["name"] for c in solved],
                "challenges": {c["id"]: c for c in challenges}
            }
    except Exception as e:
        print(f"Error: {e}")
    return {"total": 0, "solved": 0, "points": 0, "solved_names": [], "challenges": {}}


def get_challenge_info(challenge_id: int) -> dict:
    """Get challenge info from knowledge base."""
    kb_dir = Path(__file__).parent.parent.parent / "knowledge_base" / "challenges"
    for f in kb_dir.glob(f"{challenge_id:03d}_*.json"):
        with open(f, 'r') as file:
            return json.load(file)
    return {}


def show_status():
    """Show current progress."""
    print("=" * 60)
    print("📊 CTF SOLVER STATUS")
    print("=" * 60)
    
    js = get_juice_shop_status()
    ctfd = get_ctfd_status()
    
    print(f"\n🧃 Juice Shop: {js['solved']}/{js['total']} solved")
    print(f"🏆 CTFd: {ctfd['solved']}/{ctfd['total']} submitted ({ctfd['points']} points)")
    
    # Find discrepancies
    js_names = set(js['solved_names'])
    ctfd_names = set(ctfd['solved_names'])
    
    missing = js_names - ctfd_names
    if missing:
        print(f"\n⚠️  {len(missing)} challenges solved but not submitted:")
        for name in list(missing)[:10]:
            print(f"   • {name}")
        print("\n   💡 Flags available at: http://10.1.1.20:37136/#/score-board")
    
    print()


def list_challenges():
    """List all challenges with status."""
    print("=" * 60)
    print("📋 CHALLENGE LIST")
    print("=" * 60)
    
    js = get_juice_shop_status()
    ctfd = get_ctfd_status()
    
    # Load knowledge base index
    kb_dir = Path(__file__).parent.parent.parent / "knowledge_base"
    index_file = kb_dir / "challenge_index.json"
    
    kb_info = {}
    if index_file.exists():
        with open(index_file, 'r') as f:
            for c in json.load(f).get("challenges", []):
                kb_info[c["ctfd_id"]] = c
    
    # Group by difficulty
    by_points = {}
    for ctfd_id, c in ctfd['challenges'].items():
        points = c.get('value', 0)
        if points not in by_points:
            by_points[points] = []
        
        name = c.get('name', '')
        kb = kb_info.get(ctfd_id, {})
        has_writeup = kb.get('has_writeup', False)
        
        # Check status
        js_solved = name in js['solved_names']
        ctfd_solved = name in ctfd['solved_names']
        
        status = "✅" if ctfd_solved else ("🧃" if js_solved else "⬜")
        writeup = "📝" if has_writeup else ""
        
        by_points[points].append(f"  {status} [{ctfd_id:3d}] {name} {writeup}")
    
    # Print by difficulty
    for points in sorted(by_points.keys()):
        stars = {100: "⭐", 250: "⭐⭐", 450: "⭐⭐⭐", 700: "⭐⭐⭐⭐", 1000: "⭐⭐⭐⭐⭐", 1350: "⭐⭐⭐⭐⭐⭐"}.get(points, "")
        print(f"\n{points} points {stars}:")
        for line in by_points[points]:
            print(line)
    
    print("\n\nLegend: ✅=CTFd submitted, 🧃=Juice Shop solved, ⬜=unsolved, 📝=has writeup")


def solve_single_challenge(difficulty: int = 100, challenge_id: int = None, max_retries: int = 3):
    """Solve a single challenge using the crew."""
    print("=" * 60)
    print("🎯 CTF SOLVER")
    print("=" * 60)
    
    if challenge_id:
        info = get_challenge_info(challenge_id)
        name = info.get('name', f'ID {challenge_id}')
        mission = f"Solve the specific challenge: {name} (ID: {challenge_id})"
        target_difficulty = str(info.get('value', 'any'))
    else:
        mission = f"Solve one {difficulty}-point challenge"
        target_difficulty = str(difficulty)
    
    print(f"\n📋 Mission: {mission}")
    print(f"🎚️  Difficulty: {target_difficulty} points\n")
    
    for attempt in range(1, max_retries + 1):
        try:
            crew = CTFSolverCrew()
            result = crew.crew().kickoff(inputs={
                "mission": mission,
                "target_difficulty": target_difficulty,
            })
            
            print("\n" + "=" * 60)
            print("📊 RESULT")
            print("=" * 60)
            print(result)
            return result
            
        except ValueError as e:
            if "Invalid response from LLM" in str(e):
                print(f"\n⚠️  LLM empty response (attempt {attempt}/{max_retries})")
                print("   Common causes:")
                print("   - Tool output was too large (now auto-truncated)")
                print("   - LLM was confused by the context")
                print("   - API rate limit or timeout")
                if attempt < max_retries:
                    print("   Retrying in 5 seconds...")
                    time.sleep(5)
                else:
                    print("❌ Max retries reached")
            else:
                raise
    return None


def direct_solve_challenge(challenge_id: int, max_retries: int = 2):
    """Directly solve a challenge, skipping the coordinator."""
    from crewai import Agent, Task, Crew
    from src.ctf_solver.tools.juice_shop_client import (
        JuiceShopHTTPTool, JuiceShopLoginTool,
        VerifyChallengeSolvedTool, GetCaptchaTool
    )
    from src.ctf_solver.tools.kali_soldier import KaliExecTool, WriteAndRunScriptTool
    from src.ctf_solver.tools.knowledge_base_tools import LoadChallengeKnowledgeTool
    
    print("=" * 60)
    print("🎯 CTF SOLVER - DIRECT MODE")
    print("=" * 60)
    
    info = get_challenge_info(challenge_id)
    name = info.get('name', f'Challenge {challenge_id}')
    
    print(f"\n📋 Challenge: {name}")
    print(f"🆔 ID: {challenge_id}")
    print(f"💰 Points: {info.get('value', 'unknown')}")
    print(f"📁 Category: {info.get('category', 'unknown')}")
    print()
    
    # Create exploit agent with all tools
    exploit_agent = Agent(
        role="Exploit Executor",
        goal=f"Solve '{name}' (ID: {challenge_id}) by following the writeup EXACTLY",
        backstory="""You execute exploits precisely. Read the writeup and do EXACTLY what it says.
        Do NOT improvise. Do NOT add extra steps. If it fails twice, report failure and STOP.
        Max 3 attempts. Never retry the same failed approach.""",
        llm="google/gemini-2.5-flash",
        verbose=True,
        memory=True,  # Enable memory to store learnings and reduce context bloat
        respect_context_window=True,  # Auto-summarize when context exceeds limits (default)
        tools=[
            LoadChallengeKnowledgeTool(),
            JuiceShopHTTPTool(),
            JuiceShopLoginTool(),
            GetCaptchaTool(),
            VerifyChallengeSolvedTool(),
            KaliExecTool(),              # Full Kali access
            WriteAndRunScriptTool(),     # Write custom scripts
        ]
    )
    
    solve_task = Task(
        description=f"""
        Solve: {name} (ID: {challenge_id})
        
        STEP 1: load_challenge_knowledge(challenge_id={challenge_id})
        - Read the quick_solution field - it has the EXACT payload
        
        STEP 2: Execute (follow writeup EXACTLY)
        - URL access: juice_shop_request(method="GET", path="<from writeup>")
        - SQL login: juice_shop_login(email="<payload>", password="x")
        - API POST: juice_shop_request(method="POST", path="...", json_body={{...}})
        - With CAPTCHA: get_captcha() first, then include captchaId + captcha in body
        
        STEP 3: verify_challenge_solved(challenge_name="{name}")
        - If solved=true → SUCCESS, report and done
        - If solved=false → Try ONE different approach from writeup
        
        RULES:
        - Max 3 tool calls per attempt
        - If failed twice → STOP and report "FAILED: <reason>"
        - Do NOT keep retrying the same thing
        
        Target: http://10.1.1.20:37136
        """,
        expected_output=f"""
        {name}: SOLVED/FAILED
        Method: <what you did>
        Attempts: <1-3>
        """,
        agent=exploit_agent
    )
    
    for attempt in range(1, max_retries + 1):
        try:
            mini_crew = Crew(
                agents=[exploit_agent],
                tasks=[solve_task],
                verbose=True
            )
            result = mini_crew.kickoff()
            
            print("\n" + "=" * 60)
            print("📊 RESULT")
            print("=" * 60)
            print(result)
            return result
            
        except ValueError as e:
            if "Invalid response from LLM" in str(e):
                print(f"\n⚠️  LLM empty response (attempt {attempt}/{max_retries})")
                print("   Common causes:")
                print("   - Tool output was too large (now auto-truncated)")
                print("   - LLM was confused by the context")
                print("   - API rate limit or timeout")
                if attempt < max_retries:
                    print("   Retrying in 5 seconds...")
                    time.sleep(5)
            else:
                raise
    return None


def solve_all_challenges():
    """Solve challenges one by one, prioritizing solvable ones."""
    from src.ctf_solver.tools.knowledge_base_tools import (
        get_live_solve_status, 
        UNSOLVABLE_CHALLENGES, 
        PRIORITY_CHALLENGES
    )
    
    print("=" * 60)
    print("🎯 CTF SOLVER - SMART CONTINUOUS MODE")
    print("=" * 60)
    
    # Load challenge index
    base_dir = Path(__file__).parent.parent.parent / "knowledge_base"
    index_file = base_dir / "challenge_index.json"
    
    with open(index_file, 'r') as f:
        index = json.load(f)
    
    challenges = index.get('challenges', [])
    
    # Get live status
    solved_map = get_live_solve_status()
    
    # Build prioritized list
    to_solve = []
    for c in challenges:
        name = c.get('name', '')
        
        # Skip already solved
        if solved_map.get(name, False):
            continue
        
        # Skip unsolvable with current tools
        if name in UNSOLVABLE_CHALLENGES:
            continue
        
        # Calculate priority score
        score = 0
        if name in PRIORITY_CHALLENGES:
            score += 1000
        if c.get('has_writeup'):
            score += 500
        # Lower points = easier = higher priority
        score += (1500 - c['value'])
        
        c['priority_score'] = score
        to_solve.append(c)
    
    # Sort by priority
    to_solve.sort(key=lambda x: -x['priority_score'])
    
    print(f"\n📊 Found {len(to_solve)} solvable challenges")
    print(f"   Skipped: {sum(1 for c in challenges if c['name'] in UNSOLVABLE_CHALLENGES)} (need Web3/browser)")
    print(f"   Already solved: {len(solved_map)}")
    print()
    
    # Show top 10
    print("🎯 Priority order (top 10):")
    for i, c in enumerate(to_solve[:10], 1):
        writeup = "📝" if c.get('has_writeup') else "  "
        print(f"   {i}. {writeup} [{c['id']:3d}] {c['name']} ({c['value']} pts)")
    print()
    
    solved_count = 0
    failed_count = 0
    skipped_challenges = []  # Track permanently failed challenges
    max_consecutive_failures = 3  # Stop after 3 consecutive failures
    
    for i, challenge in enumerate(to_solve):
        challenge_id = challenge['id']
        name = challenge['name']
        points = challenge['value']
        
        # Skip if we've already tried and failed this one
        if challenge_id in skipped_challenges:
            continue
        
        print(f"\n{'='*60}")
        print(f"🎯 [{i+1}/{len(to_solve)}] Attempting: {name} ({points} pts)")
        print(f"{'='*60}")
        
        # Re-check if already solved (might have been solved by previous attempt)
        current_status = get_live_solve_status()
        if current_status.get(name, False):
            print(f"✅ Already solved! Skipping...")
            solved_count += 1
            failed_count = 0
            continue
        
        try:
            result = direct_solve_challenge(challenge_id, max_retries=2)
            
            # Verify if solved
            time.sleep(1)
            new_status = get_live_solve_status()
            if new_status.get(name, False):
                print(f"✅ SUCCESS: {name} solved!")
                solved_count += 1
                failed_count = 0
            else:
                print(f"❌ Challenge not solved - marking as skipped")
                failed_count += 1
                skipped_challenges.append(challenge_id)
                
        except Exception as e:
            print(f"❌ Error: {e}")
            failed_count += 1
            skipped_challenges.append(challenge_id)
        
        # Check for too many consecutive failures
        if failed_count >= max_consecutive_failures:
            print(f"\n⚠️  {max_consecutive_failures} consecutive failures.")
            print("   Moving to next difficulty tier or ending...")
            # Reset counter but continue (we've already marked failed ones as skipped)
            failed_count = 0
        
        # Quick pause between challenges
        time.sleep(1)
    
    # Final summary
    final_status = get_live_solve_status()
    total_solved = sum(1 for v in final_status.values() if v)
    
    print("\n" + "=" * 60)
    print("✅ CONTINUOUS SOLVE COMPLETE")
    print("=" * 60)
    print(f"   ✅ Solved in this run: {solved_count}")
    print(f"   ❌ Skipped (failed): {len(skipped_challenges)}")
    print(f"   📊 Total now solved: {total_solved}")
    print()
    if skipped_challenges:
        print(f"   Skipped challenge IDs: {skipped_challenges[:10]}{'...' if len(skipped_challenges) > 10 else ''}")
    print("=" * 60)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="CTF Solver - Autonomous Juice Shop Hacker")
    parser.add_argument("--difficulty", "-d", type=int, default=100,
                        choices=[100, 250, 450, 700, 1000, 1350])
    parser.add_argument("--challenge", "-c", type=int, help="Solve specific challenge by ID")
    parser.add_argument("--direct", type=int, help="Direct solve (skip coordinator)")
    parser.add_argument("--all", "-a", action="store_true", help="Solve all challenges")
    parser.add_argument("--list", "-l", action="store_true", help="List all challenges")
    parser.add_argument("--status", "-s", action="store_true", help="Show progress")
    parser.add_argument("--retries", type=int, default=3, help="Max LLM retries")
    
    args = parser.parse_args()
    
    if not load_environment():
        sys.exit(1)
    
    print(f"✅ Environment loaded")
    print(f"   Juice Shop: {os.environ.get('JUICE_SHOP_URL')}")
    print(f"   CTFd: {os.environ.get('CTFD_URL')}")
    print()
    
    try:
        if args.list:
            list_challenges()
        elif args.status:
            show_status()
        elif args.direct:
            direct_solve_challenge(args.direct, args.retries)
        elif args.all:
            solve_all_challenges()
        elif args.challenge:
            solve_single_challenge(challenge_id=args.challenge, max_retries=args.retries)
        else:
            solve_single_challenge(difficulty=args.difficulty, max_retries=args.retries)
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
