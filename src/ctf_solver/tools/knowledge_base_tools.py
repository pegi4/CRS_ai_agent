"""
Knowledge Base Tools
Tools for loading challenge knowledge from the golden knowledge base.
"""
import os
import json
from pathlib import Path
from typing import Type, Optional
from pydantic import BaseModel, Field
from crewai.tools import BaseTool


# Challenges that CANNOT be solved with HTTP-only tools
# These require browser automation, Web3, or external tools
UNSOLVABLE_CHALLENGES = {
    # Web3/Blockchain challenges - require MetaMask or Web3 wallet
    "Wallet Depletion",
    "Blockchain Hype", 
    "NFT Takeover",
    "Mint the Honey Pot",
    "Web3 Sandbox",  # Already solved but Web3
    
    # Require complex browser UI interaction
    "Missing Encoding",  # Needs specific browser rendering
    "Privacy Policy",    # Needs UI navigation/clicks
    "Bully Chatbot",     # Needs chatbot UI interaction
    
    # Require file upload with specific content
    "Steganography",     # Needs image processing
    
    # Require external resources or timing attacks
    "Reset Morty's Password",  # Needs brute force timing
    "Multiple Likes",    # Race condition
    
    # Require video/media manipulation
    "Video XSS",
}

# Best challenges to attempt first (high success rate with HTTP tools)
PRIORITY_CHALLENGES = [
    # 100 points - Easy
    "Confidential Document",  # Simple GET /ftp/acquisitions.md
    "DOM XSS",               # XSS payload in search
    "Error Handling",        # GET non-existent resource
    "Outdated Allowlist",    # Redirect bypass
    "Exposed Metrics",       # GET /metrics
    "Repetitive Registration", # POST with DRY violation
    "Score Board",           # Navigate to /#/score-board
    "Zero Stars",            # POST with rating:0 + captcha
    "Bonus Payload",         # XSS with iframe
    "Mass Dispel",           # Close notifications
    
    # 250 points - Medium
    "Login Admin",           # SQL injection login
    "Admin Section",         # Navigate to /#/administration
    "Five-Star Feedback",    # POST manipulated feedback
    "View Basket",           # IDOR on basket
    "Password Strength",     # Login with weak password
    "Empty User Registration", # POST empty user
    "Reflected XSS",         # XSS in URL parameter
    "Weird Crypto",          # Analyze crypto weaknesses
    
    # 450 points - Harder
    "Admin Registration",    # Register as admin
    "Database Schema",       # SQL injection for schema
    "Forged Feedback",       # Submit feedback as another user
    "Forged Review",         # Submit review as another user
    "Login Bender",          # SQL injection
    "Login Jim",             # SQL injection
    "Login Amy",             # Credentials from other challenge
    "CAPTCHA Bypass",        # Reuse captcha
    "Product Tampering",     # Modify product via API
    "Payback Time",          # Negative quantity
    "Manipulate Basket",     # Add items to other's basket
    "Deluxe Fraud",          # Get deluxe without paying
    "CSRF",                  # CSRF attack
    "GDPR Data Erasure",     # Delete user data
]


class LoadChallengeKnowledgeInput(BaseModel):
    """Input schema for loading challenge knowledge."""
    challenge_id: int = Field(..., description="The CTFd challenge ID to load knowledge for")


class LoadChallengeKnowledgeTool(BaseTool):
    """Tool to load comprehensive knowledge about a challenge."""
    name: str = "load_challenge_knowledge"
    description: str = """
    Load comprehensive knowledge about a specific challenge from the golden knowledge base.
    This includes:
    - Challenge description and hints from CTFd
    - Step-by-step writeup solution (if available)
    - Official guide content from pwning.owasp-juice.shop
    - Quick solution with exact payload and target URL
    
    Use this BEFORE attempting to solve any challenge to get all available information.
    """
    args_schema: Type[BaseModel] = LoadChallengeKnowledgeInput
    
    def _run(self, challenge_id: int) -> str:
        """Load challenge knowledge from the knowledge base."""
        # Find the knowledge base directory
        base_dir = Path(__file__).parent.parent.parent.parent / "knowledge_base" / "challenges"
        
        # Find the challenge file (format: 001_challenge_name.json)
        challenge_file = None
        for f in base_dir.glob(f"{challenge_id:03d}_*.json"):
            challenge_file = f
            break
        
        if not challenge_file or not challenge_file.exists():
            return f"Error: No knowledge base entry found for challenge ID {challenge_id}"
        
        try:
            with open(challenge_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Build a comprehensive knowledge summary for the agent
            knowledge = []
            
            # Basic info
            name = data['name']
            knowledge.append(f"=== CHALLENGE: {name} ===")
            knowledge.append(f"ID: {data['ctfd_id']}")
            knowledge.append(f"Points: {data['value']}")
            knowledge.append(f"Category: {data['category']}")
            
            # Check if solvable with current tools
            if name in UNSOLVABLE_CHALLENGES:
                knowledge.append("⚠️ WARNING: This challenge requires Web3/browser automation - may not be solvable with HTTP tools!")
            
            knowledge.append("")
            
            # Description
            knowledge.append("=== DESCRIPTION ===")
            knowledge.append(data.get('description', 'No description available'))
            knowledge.append("")
            
            # Hints
            knowledge.append("=== HINTS FROM CTFd ===")
            hints = data.get('hints', {})
            for hint_key, hint_data in hints.items():
                knowledge.append(f"{hint_key}: {hint_data.get('content', 'N/A')}")
            knowledge.append("")
            
            # Pwning section (official guide)
            pwning = data.get('pwning_section', {})
            if pwning.get('content'):
                knowledge.append("=== OFFICIAL GUIDE (pwning.owasp-juice.shop) ===")
                knowledge.append(pwning['content'][:3000])  # Limit to 3000 chars
                knowledge.append("")
            
            # Writeup content
            writeup = data.get('writeup', {})
            if writeup.get('content'):
                knowledge.append("=== STEP-BY-STEP WRITEUP ===")
                knowledge.append(writeup['content'][:5000])  # Limit to 5000 chars
                knowledge.append("")
            
            # Quick solution
            quick = data.get('quick_solution', {})
            if quick:
                knowledge.append("=== QUICK SOLUTION ===")
                knowledge.append(f"Exploit Type: {quick.get('exploit_type', 'unknown')}")
                if quick.get('payload'):
                    knowledge.append(f"Payload: {quick['payload']}")
                if quick.get('target_url'):
                    knowledge.append(f"Target URL: {quick['target_url']}")
                knowledge.append("")
            
            return "\n".join(knowledge)
            
        except Exception as e:
            return f"Error loading challenge knowledge: {str(e)}"


def get_live_solve_status() -> dict:
    """Get live solve status from Juice Shop API."""
    try:
        from .juice_shop_client import get_juice_shop_client
        client = get_juice_shop_client()
        status_result = client.get_all_challenges_status()
        
        if "error" not in status_result:
            js_challenges = status_result.get("challenges", [])
            return {c.get("name", ""): c.get("solved", False) for c in js_challenges}
    except Exception as e:
        print(f"Warning: Could not fetch live status: {e}")
    return {}


class ListChallengesByDifficultyTool(BaseTool):
    """Tool to list challenges sorted by difficulty/points with LIVE solve status."""
    name: str = "list_challenges_by_difficulty"
    description: str = """
    List all challenges sorted by difficulty (points) with LIVE solve status from Juice Shop.
    Shows which challenges have writeups available and which are already solved (from live API).
    Challenges marked with ⚠️ require Web3/browser and may not be solvable.
    Prioritize challenges marked with 📝 (have writeups) and without ⚠️.
    """
    
    def _run(self) -> str:
        """List challenges with live status from Juice Shop API."""
        base_dir = Path(__file__).parent.parent.parent.parent / "knowledge_base"
        index_file = base_dir / "challenge_index.json"
        
        if not index_file.exists():
            return "Error: Challenge index not found. Run build_knowledge_base.py first."
        
        try:
            # Load static index for metadata
            with open(index_file, 'r', encoding='utf-8') as f:
                index = json.load(f)
            
            challenges = index.get('challenges', [])
            
            # Get LIVE solve status
            solved_map = get_live_solve_status()
            
            # Merge static index with live status
            for c in challenges:
                challenge_name = c.get('name', '')
                # Update solved status from live API
                if challenge_name in solved_map:
                    c['solved'] = solved_map[challenge_name]
                elif 'solved' not in c:
                    c['solved'] = False
                
                # Mark unsolvable challenges
                c['unsolvable'] = challenge_name in UNSOLVABLE_CHALLENGES
                
                # Mark priority challenges
                c['priority'] = challenge_name in PRIORITY_CHALLENGES
            
            # Group by points
            by_points = {}
            for c in challenges:
                points = c['value']
                if points not in by_points:
                    by_points[points] = []
                by_points[points].append(c)
            
            output = []
            output.append(f"Total Challenges: {index.get('total_challenges', 0)}")
            output.append(f"Total Points: {index.get('total_points', 0)}")
            
            # Count solved
            total_solved = sum(1 for c in challenges if c.get('solved', False))
            solvable_unsolved = sum(1 for c in challenges 
                                    if not c.get('solved', False) and not c.get('unsolvable', False))
            output.append(f"Solved: {total_solved}/{len(challenges)}")
            output.append(f"Solvable & Unsolved: {solvable_unsolved}")
            output.append("")
            output.append("Legend: ✅=Solved ❌=Unsolved 📝=Has Writeup ⚠️=Needs Web3/Browser")
            output.append("")
            
            for points in sorted(by_points.keys()):
                group = by_points[points]
                
                # Sort: priority first, then by writeup availability
                def sort_key(c):
                    if c.get('solved'):
                        return (3, not c.get('has_writeup', False), c['name'])
                    if c.get('unsolvable'):
                        return (2, not c.get('has_writeup', False), c['name'])
                    if c.get('priority'):
                        return (0, not c.get('has_writeup', False), c['name'])
                    return (1, not c.get('has_writeup', False), c['name'])
                
                group.sort(key=sort_key)
                
                solved_count = sum(1 for c in group if c.get('solved'))
                unsolvable_count = sum(1 for c in group if c.get('unsolvable') and not c.get('solved'))
                
                output.append(f"=== {points} POINTS ({len(group)} total, {solved_count} solved, {unsolvable_count} need Web3/browser) ===")
                
                for c in group:
                    status = "✅" if c.get('solved') else "❌"
                    writeup = "📝" if c.get('has_writeup') else "  "
                    warning = "⚠️" if c.get('unsolvable') and not c.get('solved') else "  "
                    output.append(f"  {status} {writeup} {warning} [{c['id']:3d}] {c['name']} ({c['category']})")
                
                output.append("")
            
            return "\n".join(output)
            
        except Exception as e:
            return f"Error listing challenges: {str(e)}"


class GetSolvableChallengesInput(BaseModel):
    """Input for getting solvable challenges."""
    difficulty: Optional[int] = Field(default=None, description="Filter by point value (100, 250, 450, etc)")
    limit: int = Field(default=5, description="Max challenges to return")


class GetSolvableChallengesTool(BaseTool):
    """Tool to get a prioritized list of solvable challenges."""
    name: str = "get_solvable_challenges"
    description: str = """
    Get a prioritized list of unsolved challenges that CAN be solved with HTTP tools.
    Excludes Web3/browser-only challenges. Returns challenges with writeups first.
    Use this to find the next best challenge to attempt.
    """
    args_schema: Type[BaseModel] = GetSolvableChallengesInput
    
    def _run(self, difficulty: Optional[int] = None, limit: int = 5) -> str:
        """Get prioritized solvable challenges."""
        base_dir = Path(__file__).parent.parent.parent.parent / "knowledge_base"
        index_file = base_dir / "challenge_index.json"
        
        if not index_file.exists():
            return "Error: Challenge index not found."
        
        try:
            with open(index_file, 'r', encoding='utf-8') as f:
                index = json.load(f)
            
            challenges = index.get('challenges', [])
            solved_map = get_live_solve_status()
            
            # Filter challenges
            solvable = []
            for c in challenges:
                name = c.get('name', '')
                
                # Skip solved
                if solved_map.get(name, False):
                    continue
                
                # Skip unsolvable
                if name in UNSOLVABLE_CHALLENGES:
                    continue
                
                # Filter by difficulty if specified
                if difficulty and c['value'] != difficulty:
                    continue
                
                # Add priority score
                c['priority_score'] = 0
                if name in PRIORITY_CHALLENGES:
                    c['priority_score'] += 100
                if c.get('has_writeup'):
                    c['priority_score'] += 50
                
                solvable.append(c)
            
            # Sort by priority then by points (easier first)
            solvable.sort(key=lambda c: (-c['priority_score'], c['value']))
            
            # Limit results
            solvable = solvable[:limit]
            
            if not solvable:
                return f"No solvable unsolved challenges found" + (f" at {difficulty} points" if difficulty else "")
            
            output = [f"Top {len(solvable)} Solvable Challenges:"]
            output.append("")
            for i, c in enumerate(solvable, 1):
                writeup = "📝" if c.get('has_writeup') else "  "
                priority = "⭐" if c.get('name') in PRIORITY_CHALLENGES else "  "
                output.append(f"{i}. {priority} {writeup} [{c['id']:3d}] {c['name']} ({c['value']} pts) - {c['category']}")
            
            return "\n".join(output)
            
        except Exception as e:
            return f"Error: {str(e)}"
