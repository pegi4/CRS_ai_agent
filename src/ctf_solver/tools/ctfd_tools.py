"""
CTFd Platform Tools
Tools for interacting with the CTFd platform API.
"""
import os
import json
import requests
from typing import Type, Optional
from pydantic import BaseModel, Field
from crewai.tools import BaseTool


class CTFdSubmitFlagInput(BaseModel):
    """Input schema for submitting a flag."""
    challenge_id: int = Field(..., description="The ID of the challenge to submit the flag for")
    flag: str = Field(..., description="The flag to submit (40-character hex string)")


class CTFdSubmitFlagTool(BaseTool):
    """Tool to submit a flag to the CTFd platform."""
    name: str = "submit_flag"
    description: str = """
    Submit a flag to the CTFd platform for a specific challenge.
    Use this when you have successfully extracted a flag from the Juice Shop application.
    The flag should be a 40-character hexadecimal string.
    Returns whether the submission was correct or incorrect.
    """
    args_schema: Type[BaseModel] = CTFdSubmitFlagInput
    
    def _run(self, challenge_id: int, flag: str) -> str:
        """Submit a flag to CTFd."""
        ctfd_url = os.environ.get("CTFD_URL", "http://10.1.1.20:8000")
        ctfd_token = os.environ.get("CTFD_TOKEN", "")
        
        if not ctfd_token:
            return "Error: CTFD_TOKEN environment variable not set"
        
        # CTFd requires Content-Type: application/json for API requests
        headers = {
            "Authorization": f"Token {ctfd_token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        try:
            response = requests.post(
                f"{ctfd_url}/api/v1/challenges/attempt",
                headers=headers,
                json={"challenge_id": challenge_id, "submission": flag},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data", {}).get("status") == "correct":
                    return f"SUCCESS! Flag '{flag}' for challenge {challenge_id} was correct! Points awarded."
                elif data.get("data", {}).get("status") == "already_solved":
                    return f"Challenge {challenge_id} was already solved."
                else:
                    return f"INCORRECT: Flag '{flag}' for challenge {challenge_id} was wrong. Try again."
            else:
                return f"Error submitting flag: HTTP {response.status_code}"
                
        except Exception as e:
            return f"Error submitting flag: {str(e)}"


class CTFdGetChallengesTool(BaseTool):
    """Tool to get the list of unsolved challenges from CTFd."""
    name: str = "get_unsolved_challenges"
    description: str = """
    Get a list of all unsolved challenges from the CTFd platform.
    Returns challenge information including ID, name, points, and category.
    Use this to find which challenges need to be solved.
    """
    
    def _run(self) -> str:
        """Get unsolved challenges from CTFd."""
        ctfd_url = os.environ.get("CTFD_URL", "http://10.1.1.20:8000")
        ctfd_token = os.environ.get("CTFD_TOKEN", "")
        
        if not ctfd_token:
            return "Error: CTFD_TOKEN environment variable not set"
        
        # CTFd requires Content-Type: application/json for API requests
        headers = {
            "Authorization": f"Token {ctfd_token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        try:
            response = requests.get(
                f"{ctfd_url}/api/v1/challenges",
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                challenges = data.get("data", [])
                
                # Filter unsolved challenges and sort by points (easiest first)
                unsolved = [
                    {
                        "id": c["id"],
                        "name": c["name"],
                        "points": c["value"],
                        "category": c["category"],
                        "solves": c.get("solves", 0)
                    }
                    for c in challenges
                    if not c.get("solved_by_me", False)
                ]
                
                # Sort by points (easiest first)
                unsolved.sort(key=lambda x: x["points"])
                
                return json.dumps({
                    "total_unsolved": len(unsolved),
                    "challenges": unsolved
                }, indent=2)
            else:
                return f"Error getting challenges: HTTP {response.status_code}"
                
        except Exception as e:
            return f"Error getting challenges: {str(e)}"
