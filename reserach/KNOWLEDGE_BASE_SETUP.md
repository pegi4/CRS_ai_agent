# Knowledge Base Setup Guide

## Problem Statement
We need to index `https://pwning.owasp-juice.shop/` to provide context to our agents about how to solve each challenge. The Cursor IDE docs indexing tool didn't work, so we need an alternative approach.

## Solution Options

### Option 1: Web Scraping + Vector Database (Recommended)

**Advantages:**
- Automated and comprehensive
- Enables semantic search
- Easy to update
- Provides rich context to LLM agents

**Implementation Steps:**

1. **Install Dependencies**
```bash
pip install beautifulsoup4 scrapy langchain chromadb openai
```

2. **Create Web Scraper Script**
```python
# scripts/scrape_juice_shop.py
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import json
from pathlib import Path

BASE_URL = "https://pwning.owasp-juice.shop/"
VISITED = set()
CHALLENGES = []

def scrape_page(url):
    """Scrape a single page and extract challenge information"""
    if url in VISITED:
        return
    
    VISITED.add(url)
    print(f"Scraping: {url}")
    
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extract challenge information
        # This will need to be customized based on the actual HTML structure
        challenge_data = {
            "url": url,
            "title": soup.find('title').text if soup.find('title') else "",
            "content": soup.get_text(),
            "html": str(soup)
        }
        
        CHALLENGES.append(challenge_data)
        
        # Find and follow links
        for link in soup.find_all('a', href=True):
            href = link['href']
            absolute_url = urljoin(url, href)
            
            # Only follow links within the same domain
            if urlparse(absolute_url).netloc == urlparse(BASE_URL).netloc:
                if absolute_url not in VISITED:
                    scrape_page(absolute_url)
                    
    except Exception as e:
        print(f"Error scraping {url}: {e}")

# Start scraping
scrape_page(BASE_URL)

# Save to JSON
output_file = Path("knowledge_base/data/juice_shop_raw.json")
output_file.parent.mkdir(parents=True, exist_ok=True)
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(CHALLENGES, f, indent=2, ensure_ascii=False)

print(f"Scraped {len(CHALLENGES)} pages")
```

3. **Process and Structure Data**
```python
# scripts/process_challenges.py
import json
from pathlib import Path
import re

def extract_challenge_info(content, url):
    """Extract structured challenge information from scraped content"""
    
    # Pattern to find challenge names (adjust based on actual structure)
    challenge_pattern = r'Challenge:\s*(.+?)(?:\n|$)'
    
    # Pattern to find solution steps
    solution_pattern = r'Solution:\s*(.+?)(?=\n\n|\Z)'
    
    challenges = []
    
    # Extract challenge name
    challenge_match = re.search(challenge_pattern, content, re.IGNORECASE)
    if challenge_match:
        challenge_name = challenge_match.group(1).strip()
        
        # Extract solution
        solution_match = re.search(solution_pattern, content, re.DOTALL)
        solution = solution_match.group(1) if solution_match else ""
        
        challenges.append({
            "name": challenge_name,
            "url": url,
            "solution": solution,
            "content": content[:1000]  # First 1000 chars for context
        })
    
    return challenges
```

4. **Create Vector Database**
```python
# scripts/create_vectorstore.py
from langchain.document_loaders import JSONLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import Chroma
from pathlib import Path

# Load scraped data
loader = JSONLoader(
    file_path="knowledge_base/data/juice_shop_raw.json",
    jq_schema=".[]",
    text_content=False
)
documents = loader.load()

# Split documents into chunks
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200
)
chunks = text_splitter.split_documents(documents)

# Create embeddings and vector store
embeddings = OpenAIEmbeddings()
vectorstore = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    persist_directory="knowledge_base/vectorstore"
)

print(f"Created vectorstore with {len(chunks)} chunks")
```

### Option 2: Manual Extraction + JSON Database (Simpler)

**Advantages:**
- No web scraping complexity
- Full control over data structure
- Faster to implement initially

**Implementation:**

1. **Manually extract challenge-solution mappings**
2. **Create structured JSON file**

```json
// knowledge_base/data/challenges.json
{
  "challenges": [
    {
      "name": "Web3 Sandbox",
      "category": "Broken Access Control",
      "difficulty": 1,
      "points": 100,
      "solution_url": "https://pwning.owasp-juice.shop/companion-guide/latest/part2/broken-access-control.html#_find_an_accidentally_deployed_code_sandbox",
      "solution_steps": [
        "Navigate to the Score Board",
        "Look for the Web3 sandbox link",
        "Click on it to access the sandbox",
        "The flag will be displayed"
      ],
      "exploit_method": "Direct navigation",
      "vulnerability_type": "Broken Access Control"
    }
  ]
}
```

3. **Create simple search function**
```python
# tools/knowledge_search.py
import json
from pathlib import Path
from typing import List, Dict

class KnowledgeBase:
    def __init__(self, data_file: str = "knowledge_base/data/challenges.json"):
        with open(data_file, 'r') as f:
            self.data = json.load(f)
    
    def find_challenge(self, challenge_name: str) -> Dict:
        """Find challenge by exact name"""
        for challenge in self.data['challenges']:
            if challenge['name'].lower() == challenge_name.lower():
                return challenge
        return None
    
    def search_challenges(self, query: str) -> List[Dict]:
        """Search challenges by keyword"""
        results = []
        query_lower = query.lower()
        
        for challenge in self.data['challenges']:
            if (query_lower in challenge['name'].lower() or
                query_lower in challenge.get('category', '').lower() or
                query_lower in challenge.get('vulnerability_type', '').lower()):
                results.append(challenge)
        
        return results
```

### Option 3: Hybrid Approach (Best of Both Worlds)

**Strategy:**
1. Start with Option 2 (manual JSON) for quick implementation
2. Gradually add more challenges as you discover them
3. Later, implement Option 1 (scraping) to automate updates

## Recommended Implementation Plan

### Phase 1: Quick Start (This Week)
1. Create basic JSON structure with 5-10 most common challenges
2. Implement simple search function
3. Integrate with Knowledge Base Agent

### Phase 2: Expansion (Next Week)
1. Add more challenges to JSON as you encounter them
2. Refine data structure based on actual needs
3. Add metadata (difficulty, category, etc.)

### Phase 3: Automation (Later)
1. Implement web scraper
2. Create vector database
3. Enable semantic search

## Integration with CrewAI Agent

```python
# agents/knowledge_base.py
from crewai import Agent
from tools.knowledge_search import KnowledgeBase

class KnowledgeBaseAgent:
    def __init__(self):
        self.kb = KnowledgeBase()
        self.agent = Agent(
            role='Knowledge Base Specialist',
            goal='Provide relevant solution guides for CTF challenges',
            backstory='You have extensive knowledge of OWASP Juice Shop vulnerabilities and solutions.',
            tools=[self.search_knowledge_base],
            verbose=True
        )
    
    def search_knowledge_base(self, challenge_name: str) -> str:
        """Search for challenge solution in knowledge base"""
        challenge = self.kb.find_challenge(challenge_name)
        if challenge:
            return f"""
            Challenge: {challenge['name']}
            Category: {challenge['category']}
            Solution Steps:
            {chr(10).join(f"{i+1}. {step}" for i, step in enumerate(challenge['solution_steps']))}
            Solution URL: {challenge['solution_url']}
            """
        else:
            # Try fuzzy search
            results = self.kb.search_challenges(challenge_name)
            if results:
                return f"Found {len(results)} similar challenges. Try: {', '.join(r['name'] for r in results)}"
            return "Challenge not found in knowledge base."
```

## Quick Start Script

Create a simple script to get started immediately:

```python
# scripts/quick_setup_kb.py
import json
from pathlib import Path

# Create directory structure
Path("knowledge_base/data").mkdir(parents=True, exist_ok=True)
Path("knowledge_base/vectorstore").mkdir(parents=True, exist_ok=True)

# Create initial challenges.json with a few examples
initial_challenges = {
    "challenges": [
        {
            "name": "Web3 Sandbox",
            "category": "Broken Access Control",
            "difficulty": 1,
            "points": 100,
            "solution_url": "https://pwning.owasp-juice.shop/companion-guide/latest/part2/broken-access-control.html#_find_an_accidentally_deployed_code_sandbox",
            "solution_steps": [
                "Navigate to /#/score-board",
                "Look for the Web3 sandbox link",
                "Click on it to access the sandbox",
                "The flag will be displayed in the sandbox interface"
            ],
            "exploit_method": "Direct navigation",
            "vulnerability_type": "Broken Access Control"
        }
        # Add more challenges as you discover them
    ]
}

# Save to file
with open("knowledge_base/data/challenges.json", 'w') as f:
    json.dump(initial_challenges, f, indent=2)

print("Knowledge base initialized!")
print("Add more challenges to knowledge_base/data/challenges.json")
```

## Next Steps

1. **Run quick setup script** to create initial structure
2. **Manually add 5-10 challenges** you've already solved or know about
3. **Test the search function** with your agents
4. **Gradually expand** as you solve more challenges
5. **Consider automation** once you have a good understanding of the data structure
