#!/usr/bin/env python3
"""
CTFd API Client
Handles all communication with the CTFd platform.
"""

import requests
from typing import Dict, List, Optional
import json

class CTFdClient:
    def __init__(self, base_url: str, access_token: str):
        self.base_url = base_url.rstrip('/')
        self.headers = {
            "Authorization": f"Token {access_token}",
            "Content-Type": "application/json"
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
    
    def _get(self, endpoint: str) -> Optional[Dict]:
        """Make a GET request to the API"""
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.session.get(url, timeout=30)
            if response.status_code == 200:
                return response.json()
            else:
                print(f"Error {response.status_code}: {endpoint}")
                return None
        except Exception as e:
            print(f"Request failed: {e}")
            return None
    
    def _post(self, endpoint: str, data: Dict) -> Optional[Dict]:
        """Make a POST request to the API"""
        url = f"{self.base_url}{endpoint}"
        try:
            response = self.session.post(url, json=data, timeout=30)
            return response.json()
        except Exception as e:
            print(f"Request failed: {e}")
            return None
    
    def get_challenges(self) -> List[Dict]:
        """Get all challenges"""
        result = self._get("/api/v1/challenges")
        if result and result.get("success"):
            return result.get("data", [])
        return []
    
    def get_challenge(self, challenge_id: int) -> Optional[Dict]:
        """Get challenge details including hint IDs"""
        result = self._get(f"/api/v1/challenges/{challenge_id}")
        if result and result.get("success"):
            return result.get("data")
        return None
    
    def get_hint(self, hint_id: int) -> Optional[Dict]:
        """Get hint content"""
        result = self._get(f"/api/v1/hints/{hint_id}")
        if result and result.get("success"):
            return result.get("data")
        return None
    
    def get_my_solves(self) -> List[Dict]:
        """Get challenges already solved"""
        result = self._get("/api/v1/users/me/solves")
        if result and result.get("success"):
            return result.get("data", [])
        return []
    
    def submit_flag(self, challenge_id: int, flag: str) -> Dict:
        """Submit a flag for a challenge"""
        result = self._post("/api/v1/challenges/attempt", {
            "challenge_id": challenge_id,
            "submission": flag
        })
        return result if result else {"success": False, "data": {"status": "error"}}


if __name__ == "__main__":
    # Test the client
    import os
    
    CTFD_URL = "http://10.1.1.20:8000"
    ACCESS_TOKEN = os.environ.get("CTFD_TOKEN", "ctfd_a0c025e7ad1af9f3b0ed5d3e3ce384a6ba04dbb1aa6bc5ae23722848d86f4c28")
    
    client = CTFdClient(CTFD_URL, ACCESS_TOKEN)
    
    print("Testing CTFd API Client...")
    challenges = client.get_challenges()
    print(f"Found {len(challenges)} challenges")
    
    if challenges:
        # Get details of first challenge
        challenge = client.get_challenge(challenges[0]['id'])
        print(f"First challenge: {challenge['name']}")
        
        # Get hints if available
        if challenge.get('hints'):
            hint = client.get_hint(challenge['hints'][0]['id'])
            if hint:
                print(f"First hint: {hint.get('content', 'N/A')[:100]}...")
