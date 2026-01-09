#!/usr/bin/env python3
"""
Knowledge Base Builder
Builds the golden knowledge base by combining:
1. CTFd challenge data and hints
2. pwning.owasp-juice.shop sections
3. GitHub writeup files
"""

import os
import sys
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse, unquote

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

import requests
from bs4 import BeautifulSoup

from ctfd_client import CTFdClient


# Configuration
CTFD_URL = "http://10.1.1.20:8000"
ACCESS_TOKEN = os.environ.get("CTFD_TOKEN", "ctfd_a0c025e7ad1af9f3b0ed5d3e3ce384a6ba04dbb1aa6bc5ae23722848d86f4c28")

# Paths
BASE_DIR = Path(__file__).parent.parent
CHALLENGES_DIR = BASE_DIR / "challenges"
WRITEUP_DIR = BASE_DIR / "writeup"
PWNING_CACHE_DIR = BASE_DIR / "pwning_cache"

# Rate limiting
REQUEST_DELAY = 0.5  # seconds between requests


def slugify(text: str) -> str:
    """Convert text to a URL-safe slug"""
    text = text.lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[-\s]+', '_', text)
    return text.strip('_')


def extract_url_from_hint(hint_content: str) -> Optional[str]:
    """Extract pwning.owasp-juice.shop URL from hint content"""
    if not hint_content:
        return None
    
    # Look for pwning.owasp-juice.shop URLs
    pattern = r'https?://pwning\.owasp-juice\.shop[^\s<>"\']*'
    match = re.search(pattern, hint_content)
    
    if match:
        return match.group(0)
    return None


def fetch_pwning_page(url: str) -> Optional[str]:
    """Fetch and cache a pwning.owasp-juice.shop page"""
    if '#' in url:
        base_url = url.split('#')[0]
    else:
        base_url = url
    
    # Create cache filename from URL
    parsed = urlparse(base_url)
    cache_file = PWNING_CACHE_DIR / f"{parsed.path.replace('/', '_')}.html"
    
    # Check cache first
    if cache_file.exists():
        with open(cache_file, 'r', encoding='utf-8') as f:
            return f.read()
    
    # Fetch the page
    try:
        print(f"  Fetching: {base_url}")
        response = requests.get(base_url, timeout=30)
        if response.status_code == 200:
            content = response.text
            # Cache it
            with open(cache_file, 'w', encoding='utf-8') as f:
                f.write(content)
            return content
    except Exception as e:
        print(f"  Error fetching {base_url}: {e}")
    
    return None


def extract_pwning_section(html_content: str, section_id: str) -> str:
    """Extract a specific section from pwning.owasp-juice.shop HTML"""
    if not html_content or not section_id:
        return ""
    
    soup = BeautifulSoup(html_content, 'html.parser')
    
    # Find the section by ID
    section = soup.find(id=section_id)
    
    if not section:
        # Try without leading underscore
        if section_id.startswith('_'):
            section = soup.find(id=section_id[1:])
    
    if not section:
        return f"Section '{section_id}' not found"
    
    # Get the section content
    content_parts = []
    
    # Get the header text
    if section.name in ['h2', 'h3', 'h4']:
        content_parts.append(section.get_text().strip())
    
    # Get all content until next section header
    for sibling in section.find_next_siblings():
        # Stop at next section header with an ID
        if sibling.name in ['h2', 'h3'] and sibling.get('id'):
            break
        
        # Get text content
        text = sibling.get_text().strip()
        if text:
            content_parts.append(text)
    
    return '\n\n'.join(content_parts)


def find_writeup_file(challenge_name: str) -> Optional[Path]:
    """Find the matching writeup file for a challenge"""
    name_slug = slugify(challenge_name)
    
    # Search patterns to try
    patterns = [
        f"**/{name_slug}.md",
        f"**/{name_slug.replace('_', '-')}.md",
        f"**/*{name_slug}*.md",
    ]
    
    # Also try variations
    name_variations = [
        challenge_name.lower().replace(' ', '_'),
        challenge_name.lower().replace(' ', '-'),
        challenge_name.lower().replace("'", ''),
    ]
    
    for variation in name_variations:
        patterns.append(f"**/{variation}.md")
        patterns.append(f"**/*{variation}*.md")
    
    for pattern in patterns:
        matches = list(WRITEUP_DIR.glob(pattern))
        if matches:
            # Filter out non-challenge files
            for match in matches:
                if match.parent.name in ['1-star', '2-stars', '3-stars', '4-stars', '5-stars', '6-stars']:
                    return match
    
    return None


def read_writeup_content(writeup_path: Path) -> str:
    """Read writeup file content"""
    try:
        with open(writeup_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        return f"Error reading writeup: {e}"


def extract_difficulty_from_writeup(content: str) -> int:
    """Extract difficulty level from writeup content"""
    # Look for star patterns like "⭐⭐⭐" or "(3/6)"
    star_match = re.search(r'⭐+', content)
    if star_match:
        return len(star_match.group(0))
    
    level_match = re.search(r'\((\d)/6\)', content)
    if level_match:
        return int(level_match.group(1))
    
    return 0


def extract_quick_solution(writeup_content: str) -> Dict:
    """Extract quick solution info from writeup"""
    solution = {
        "exploit_type": "unknown",
        "payload": None,
        "target_url": None,
        "steps": []
    }
    
    # Try to extract exploit type from category
    if 'SQL Injection' in writeup_content or 'SQLi' in writeup_content:
        solution["exploit_type"] = "sqli"
    elif 'XSS' in writeup_content:
        solution["exploit_type"] = "xss"
    elif 'Access Control' in writeup_content:
        solution["exploit_type"] = "access_control"
    
    # Try to extract payloads (look for code blocks)
    code_blocks = re.findall(r'`([^`]+)`', writeup_content)
    for block in code_blocks:
        if '<' in block or 'OR' in block or 'SELECT' in block:
            solution["payload"] = block
            break
    
    # Try to extract URL patterns
    url_match = re.search(r'(/#/[^\s`"\']+)', writeup_content)
    if url_match:
        solution["target_url"] = url_match.group(1)
    
    return solution


def build_challenge_data(
    challenge: Dict,
    details: Dict,
    hints: List[Dict],
    writeup_path: Optional[Path],
    pwning_content: str
) -> Dict:
    """Build the complete challenge data structure"""
    
    # Read writeup content if available
    writeup_content = ""
    if writeup_path:
        writeup_content = read_writeup_content(writeup_path)
    
    # Build the challenge data
    data = {
        "ctfd_id": challenge["id"],
        "name": challenge["name"],
        "value": challenge["value"],
        "category": challenge["category"],
        "description": details.get("description", ""),
        "solved_by_me": challenge.get("solved_by_me", False),
        "solves": challenge.get("solves", 0),
        
        "hints": {},
        "pwning_section": {
            "url": None,
            "section_id": None,
            "content": pwning_content
        },
        "writeup": {
            "file": str(writeup_path.relative_to(BASE_DIR)) if writeup_path else None,
            "content": writeup_content
        },
        "quick_solution": extract_quick_solution(writeup_content) if writeup_content else {},
        
        "status": "solved" if challenge.get("solved_by_me", False) else "pending",
        "solved_at": None,
        "flag": None
    }
    
    # Add hints
    for i, hint in enumerate(hints, 1):
        hint_key = f"hint_{i}"
        data["hints"][hint_key] = {
            "id": hint.get("id"),
            "cost": hint.get("cost", 0),
            "content": hint.get("content", "")
        }
        
        # Check for pwning URL in hint
        pwning_url = extract_url_from_hint(hint.get("content", ""))
        if pwning_url and not data["pwning_section"]["url"]:
            data["pwning_section"]["url"] = pwning_url
            if '#' in pwning_url:
                data["pwning_section"]["section_id"] = pwning_url.split('#')[1]
    
    return data


def build_knowledge_base():
    """Main function to build the knowledge base"""
    print("=" * 60)
    print("Building Knowledge Base")
    print("=" * 60)
    
    # Ensure directories exist
    CHALLENGES_DIR.mkdir(parents=True, exist_ok=True)
    PWNING_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Initialize CTFd client
    print(f"\nConnecting to CTFd: {CTFD_URL}")
    client = CTFdClient(CTFD_URL, ACCESS_TOKEN)
    
    # Fetch all challenges
    print("\nFetching challenges...")
    challenges = client.get_challenges()
    print(f"Found {len(challenges)} challenges")
    
    if not challenges:
        print("ERROR: No challenges found. Check your token and connection.")
        return
    
    # Build challenge index
    challenge_index = {
        "total_challenges": len(challenges),
        "total_points": sum(c["value"] for c in challenges),
        "challenges": []
    }
    
    # Process each challenge
    for i, challenge in enumerate(challenges, 1):
        print(f"\n[{i}/{len(challenges)}] Processing: {challenge['name']}")
        
        # Get challenge details
        details = client.get_challenge(challenge["id"])
        if not details:
            print(f"  ⚠️ Could not fetch details")
            continue
        
        # Fetch hints
        hints = []
        for hint_ref in details.get("hints", []):
            hint = client.get_hint(hint_ref["id"])
            if hint:
                hints.append(hint)
                print(f"  ✅ Fetched hint {hint_ref['id']}")
            time.sleep(REQUEST_DELAY)
        
        # Find writeup file
        writeup_path = find_writeup_file(challenge["name"])
        if writeup_path:
            print(f"  ✅ Found writeup: {writeup_path.name}")
        else:
            print(f"  ⚠️ No writeup found")
        
        # Fetch pwning.owasp-juice.shop section
        pwning_content = ""
        for hint in hints:
            pwning_url = extract_url_from_hint(hint.get("content", ""))
            if pwning_url:
                print(f"  📖 Found pwning URL")
                html_content = fetch_pwning_page(pwning_url)
                if html_content and '#' in pwning_url:
                    section_id = pwning_url.split('#')[1]
                    pwning_content = extract_pwning_section(html_content, section_id)
                    if pwning_content and "not found" not in pwning_content.lower():
                        print(f"  ✅ Extracted pwning section ({len(pwning_content)} chars)")
                    else:
                        print(f"  ⚠️ Could not extract section: {section_id}")
                break
        
        # Build challenge data
        challenge_data = build_challenge_data(
            challenge, details, hints, writeup_path, pwning_content
        )
        
        # Save challenge file
        filename = f"{challenge['id']:03d}_{slugify(challenge['name'])}.json"
        filepath = CHALLENGES_DIR / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(challenge_data, f, indent=2, ensure_ascii=False)
        
        print(f"  💾 Saved: {filename}")
        
        # Add to index
        challenge_index["challenges"].append({
            "id": challenge["id"],
            "name": challenge["name"],
            "value": challenge["value"],
            "category": challenge["category"],
            "file": filename,
            "has_writeup": writeup_path is not None,
            "has_pwning_section": bool(pwning_content),
            "solved": challenge.get("solved_by_me", False)
        })
        
        time.sleep(REQUEST_DELAY)
    
    # Save challenge index
    index_file = BASE_DIR / "challenge_index.json"
    with open(index_file, 'w', encoding='utf-8') as f:
        json.dump(challenge_index, f, indent=2, ensure_ascii=False)
    
    print(f"\n{'=' * 60}")
    print("Knowledge Base Build Complete!")
    print(f"{'=' * 60}")
    print(f"Total challenges: {challenge_index['total_challenges']}")
    print(f"Total points: {challenge_index['total_points']}")
    print(f"Challenges with writeups: {sum(1 for c in challenge_index['challenges'] if c['has_writeup'])}")
    print(f"Challenges with pwning sections: {sum(1 for c in challenge_index['challenges'] if c['has_pwning_section'])}")
    print(f"\nFiles saved to: {CHALLENGES_DIR}")
    print(f"Index saved to: {index_file}")


if __name__ == "__main__":
    build_knowledge_base()
