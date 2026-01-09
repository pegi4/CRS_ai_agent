# System Design: Autonomous OWASP Juice Shop CTF Agent Swarm

## 1. System Architecture Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Host Machine (Mac)                      │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              CrewAI Agent Swarm (Python)                 │  │
│  │                                                           │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │  │
│  │  │ Coordinator  │  │  Recon Agent │  │  Exploit     │  │  │
│  │  │   Agent      │  │              │  │  Agent       │  │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘  │  │
│  │                                                           │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │  │
│  │  │  Flag        │  │  Knowledge   │  │  Submission  │  │  │
│  │  │  Validator   │  │  Base Agent  │  │  Agent       │  │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘  │  │
│  └──────────────────────────────────────────────────────────┘  │
│                           │                                      │
│                           │ Docker SDK                            │
│                           ▼                                      │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │         Docker Container: kali_soldier                   │  │
│  │  (nmap, sqlmap, curl, strings, burp, etc.)              │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                           │
                           │ VPN Network
                           ▼
        ┌──────────────────────────────────────┐
        │  CTFd Platform: 10.1.1.20:8000       │
        │  (Challenge List, Flag Submission)   │
        └──────────────────────────────────────┘
                           │
                           ▼
        ┌──────────────────────────────────────┐
        │  Juice Shop: 10.1.1.20:37136         │
        │  (Target Application)                 │
        └──────────────────────────────────────┘
```

## 2. Agent Roles & Responsibilities

### 2.1 Coordinator Agent (Orchestrator)
**Role:** Master coordinator that manages the overall CTF strategy
- **Responsibilities:**
  - Fetches challenge list from CTFd platform (http://10.1.1.20:8000/)
  - Prioritizes challenges based on points and difficulty
  - Assigns challenges to specialized agents
  - Tracks progress and maintains state
  - Coordinates between agents
  - Manages retry logic and error handling

**Tools:**
- Playwright (browser automation for CTFd)
- Challenge parser
- State manager

### 2.2 Reconnaissance Agent
**Role:** Gathers intelligence about the target application
- **Responsibilities:**
  - Performs initial reconnaissance (port scanning, service detection)
  - Maps application structure (endpoints, forms, APIs)
  - Identifies potential attack vectors
  - Discovers hidden features and endpoints
  - Documents findings for exploit agents

**Tools:**
- Docker exec (nmap, curl, wget)
- Playwright (browser automation)
- HTTP client tools

### 2.3 Knowledge Base Agent
**Role:** Manages and retrieves information from pwning.owasp-juice.shop
- **Responsibilities:**
  - Maintains indexed knowledge base of Juice Shop vulnerabilities
  - Retrieves relevant documentation for specific challenges
  - Provides context to exploit agents
  - Maps challenge names to solution guides

**Tools:**
- Vector database (for semantic search)
- Web scraper (for initial indexing)
- Document parser

### 2.4 Exploit Agent (Specialized Workers)
**Role:** Executes specific vulnerability exploits
- **Responsibilities:**
  - Receives challenge assignment from Coordinator
  - Retrieves relevant knowledge from Knowledge Base Agent
  - Plans and executes exploit attempts
  - Extracts flags from successful exploits
  - Documents exploit process

**Specializations:**
- **SQL Injection Agent:** SQLi, NoSQL injection
- **XSS Agent:** Reflected, Stored, DOM-based XSS
- **Authentication Agent:** Broken auth, session management
- **Access Control Agent:** IDOR, privilege escalation
- **API Agent:** Broken object level authorization, mass assignment
- **File Upload Agent:** Path traversal, file upload vulnerabilities

**Tools:**
- Docker exec (sqlmap, curl, custom scripts)
- Playwright (for browser-based exploits)
- Custom exploit scripts

### 2.5 Flag Validator Agent
**Role:** Validates and formats discovered flags
- **Responsibilities:**
  - Validates flag format (CTFd flag format)
  - Checks if flag was already discovered
  - Formats flag for submission
  - Updates flag database

**Tools:**
- Flag format validator
- Database interface

### 2.6 Submission Agent (Optional - Manual Mode)
**Role:** Handles flag submission to CTFd platform
- **Responsibilities:**
  - Submits flags to CTFd platform via Playwright
  - Tracks submission results
  - Updates challenge status
  - Handles rate limiting and errors

**Note:** In manual mode, flags are saved to CSV/JSON for manual submission

**Tools:**
- Playwright (browser automation)
- CTFd API client (if available)

## 3. Data Flow & Workflow

### 3.1 Initialization Phase
```
1. Coordinator Agent starts
2. Connects to CTFd platform (http://10.1.1.20:8000/)
3. Authenticates (if needed) or uses session
4. Fetches challenge list
5. Loads knowledge base (pwning.owasp-juice.shop content)
6. Initializes state database (challenges, flags, progress)
```

### 3.2 Challenge Processing Loop
```
For each challenge (prioritized by points):
  1. Coordinator assigns challenge to appropriate Exploit Agent
  2. Knowledge Base Agent retrieves relevant documentation
  3. Recon Agent (if needed) gathers target-specific intelligence
  4. Exploit Agent:
     a. Analyzes challenge description and hints
     b. Consults knowledge base
     c. Plans exploit strategy
     d. Executes exploit via kali_soldier container
     e. Extracts flag (if successful)
  5. Flag Validator validates flag format
  6. Flag saved to database/CSV
  7. Submission Agent (or manual) submits flag
  8. Coordinator updates challenge status
  9. Repeat for next challenge
```

### 3.3 Exploit Execution Flow
```
Exploit Agent receives challenge:
  ↓
Knowledge Base Agent provides context
  ↓
Exploit Agent plans attack:
  - Identifies vulnerability type
  - Selects appropriate tools
  - Constructs exploit payload
  ↓
Execute via Docker SDK:
  - container.exec_run("tool command")
  - Parse output
  ↓
Extract flag from response
  ↓
Validate and store flag
```

## 4. Knowledge Base Management

### 4.1 Indexing Strategy for pwning.owasp-juice.shop

**Option 1: Web Scraping + Vector Database (Recommended)**
- Use `beautifulsoup4` or `scrapy` to crawl the site
- Extract challenge names, descriptions, and solution steps
- Create embeddings using OpenAI/Anthropic
- Store in vector database (Chroma, FAISS, or Pinecone)
- Enable semantic search for challenge matching

**Option 2: Static Documentation**
- Manually download/export key pages
- Store as markdown/text files
- Use simple text search or regex matching
- Less flexible but simpler

**Option 3: Hybrid Approach**
- Pre-index all challenge pages
- Store as structured JSON with challenge name → solution mapping
- Use vector search for fuzzy matching
- Fallback to exact name matching

### 4.2 Knowledge Base Structure
```json
{
  "challenge_name": "Web3 Sandbox",
  "category": "Broken Access Control",
  "difficulty": 1,
  "points": 100,
  "solution_url": "https://pwning.owasp-juice.shop/...",
  "solution_steps": [
    "Navigate to /#/score-board",
    "Look for Web3 sandbox link",
    "..."
  ],
  "exploit_payload": "...",
  "expected_flag_format": "..."
}
```

## 5. Flag Submission Strategy

### 5.1 Manual Submission Mode (Initial Approach)
**Rationale:** 
- Avoids complex browser automation initially
- Allows manual verification
- Reduces risk of rate limiting issues
- Easier to debug

**Implementation:**
- Flags stored in structured format (CSV/JSON)
- Format: `challenge_name, flag, points, timestamp, status`
- Manual copy-paste to CTFd platform

**File Format (CSV):**
```csv
challenge_name,flag,points,timestamp,status,notes
Web3 Sandbox,FLAG{abc123...},100,2026-01-15T10:30:00,discovered,Found via scoreboard
```

### 5.2 Automated Submission Mode (Future Enhancement)
- Use Playwright to automate CTFd submission
- Handle authentication and session management
- Implement rate limiting and retry logic
- Track submission success/failure

## 6. State Management

### 6.1 Challenge State Database
```python
{
  "challenge_id": "web3-sandbox",
  "name": "Web3 Sandbox",
  "points": 100,
  "difficulty": 1,
  "status": "pending|in_progress|solved|failed",
  "assigned_agent": "exploit_agent_1",
  "attempts": 0,
  "flags_found": [],
  "last_attempt": "2026-01-15T10:30:00",
  "hints_unlocked": []
}
```

### 6.2 Flag Database
```python
{
  "flag_id": "uuid",
  "challenge_id": "web3-sandbox",
  "flag_value": "FLAG{abc123...}",
  "discovered_at": "2026-01-15T10:30:00",
  "validated": true,
  "submitted": false,
  "submitted_at": null,
  "points_awarded": 100
}
```

## 7. Tools & Integration Points

### 7.1 Docker Integration
```python
# Example: Execute command in kali_soldier
import docker

client = docker.from_env()
container = client.containers.get('kali_soldier')
result = container.exec_run('nmap -sV 10.1.1.20:37136')
```

### 7.2 Playwright Integration
```python
# Example: Fetch challenges from CTFd
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto('http://10.1.1.20:8000/')
    # Extract challenge list
```

### 7.3 Knowledge Base Integration
```python
# Example: Search knowledge base
from langchain.vectorstores import Chroma

vectorstore = Chroma.from_documents(docs, embeddings)
results = vectorstore.similarity_search("Web3 Sandbox", k=3)
```

## 8. Error Handling & Resilience

### 8.1 Retry Logic
- Failed exploits: Retry with different approach
- Network errors: Exponential backoff
- Container errors: Restart container connection

### 8.2 Logging & Monitoring
- Comprehensive logging for all agent actions
- Progress tracking dashboard
- Error alerts and notifications

## 9. Security Considerations

### 9.1 Safety Measures
- Never execute destructive commands (`rm -rf`, etc.)
- Validate all user inputs before Docker exec
- Sandbox all exploit attempts
- Rate limiting for API calls

### 9.2 Ethical Boundaries
- Only target assigned instance (10.1.1.20:37136)
- No attacks on infrastructure
- Respect rate limits

## 10. Implementation Phases

### Phase 1: Foundation (Week 1)
- [ ] Set up CrewAI project structure
- [ ] Implement Coordinator Agent
- [ ] Create Docker integration layer
- [ ] Build challenge fetcher (CTFd)
- [ ] Index pwning.owasp-juice.shop knowledge base

### Phase 2: Core Agents (Week 2)
- [ ] Implement Recon Agent
- [ ] Implement Knowledge Base Agent
- [ ] Create basic Exploit Agent
- [ ] Build Flag Validator
- [ ] Implement manual flag submission (CSV)

### Phase 3: Specialized Exploit Agents (Week 3)
- [ ] SQL Injection Agent
- [ ] XSS Agent
- [ ] Authentication Agent
- [ ] Access Control Agent
- [ ] API Agent

### Phase 4: Automation & Optimization (Week 4)
- [ ] Automated flag submission
- [ ] Performance optimization
- [ ] Error handling improvements
- [ ] Progress dashboard
- [ ] Final testing and tuning

## 11. File Structure

```
CRS_ai_agent/
├── agents/
│   ├── coordinator.py
│   ├── recon.py
│   ├── knowledge_base.py
│   ├── exploit/
│   │   ├── base.py
│   │   ├── sqli.py
│   │   ├── xss.py
│   │   └── ...
│   ├── flag_validator.py
│   └── submission.py
├── tools/
│   ├── docker_exec.py
│   ├── playwright_client.py
│   ├── ctf_platform.py
│   └── knowledge_search.py
├── knowledge_base/
│   ├── data/
│   │   └── juice_shop_challenges.json
│   └── vectorstore/
├── data/
│   ├── flags.csv
│   ├── challenges.json
│   └── state.db
├── config/
│   ├── agents.yaml
│   └── settings.yaml
├── main.py
└── requirements.txt
```

## 12. Key Design Decisions

### 12.1 Why CrewAI?
- **Multi-agent orchestration:** Natural fit for specialized agents
- **Task-based workflow:** Perfect for challenge-based CTF
- **Tool integration:** Easy integration with Docker, Playwright
- **LLM flexibility:** Supports OpenAI and Anthropic

### 12.2 Why Manual Flag Submission Initially?
- **Reduces complexity:** Focus on exploit logic first
- **Allows verification:** Manual check before submission
- **Avoids automation issues:** CTFd platform may have anti-bot measures
- **Easier debugging:** Clear separation of concerns

### 12.3 Why Vector Database for Knowledge Base?
- **Semantic search:** Find relevant solutions even with different wording
- **Scalability:** Easy to add more documentation
- **Context retrieval:** Provides relevant context to LLM agents
- **Flexibility:** Can update knowledge base without code changes

## 13. Success Metrics

- **Points Accumulated:** Target 30,000 points
- **Challenge Completion Rate:** % of challenges solved
- **Flag Discovery Rate:** Flags found per hour
- **Exploit Success Rate:** Successful exploits / total attempts
- **Time to Flag:** Average time from challenge assignment to flag discovery
