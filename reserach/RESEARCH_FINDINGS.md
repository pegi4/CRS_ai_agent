# Research Findings & System Design

**Date:** January 9, 2026  
**Goal:** 30,000 CTF points by January 25, 2026  
**Current Progress:** 350 points (2 challenges solved)

---

## Table of Contents
1. [Key Discoveries](#key-discoveries)
2. [System Architecture](#system-architecture)
3. [CTFd API Reference](#ctfd-api-reference)
4. [Challenge Analysis](#challenge-analysis)
5. [Knowledge Base Sources](#knowledge-base-sources)
6. [Agent Strategy](#agent-strategy)
7. [Technical Implementation](#technical-implementation)
8. [Deployment Plan](#deployment-plan)

---

## Key Discoveries

### 1. Flag Flow (CRITICAL)
```
┌─────────────────┐         ┌─────────────────┐         ┌─────────────────┐
│   Juice Shop    │ ──────► │   Flag Hash     │ ──────► │   CTFd API      │
│ (Solve exploit) │         │ (SHA-1 format)  │         │   (Submit)      │
│ 10.1.1.20:37136 │         │ 40 hex chars    │         │ 10.1.1.20:8000  │
└─────────────────┘         └─────────────────┘         └─────────────────┘
```

**Important:** Flags are NOT stored in CTFd! They appear in Juice Shop when you solve a challenge.

### 2. Flag Format
- SHA-1 hash: 40 hexadecimal characters
- Example: `690fa3247a99d651e0b26f947baf0b79b4f404a9`
- Appears in green notification on Juice Shop when challenge is solved

### 3. CTFd API - What Works

| Endpoint | Status | Notes |
|----------|--------|-------|
| `GET /api/v1/challenges` | ✅ Works | Returns all challenges with IDs, names, points |
| `GET /api/v1/challenges/{id}` | ✅ Works | Returns challenge details + hint IDs |
| `GET /api/v1/hints/{id}` | ✅ Works | Returns hint content (need exact ID) |
| `POST /api/v1/challenges/attempt` | ✅ Works | Submit flag - returns success/failure |
| `GET /api/v1/users/me` | ✅ Works | Returns user info |
| `GET /api/v1/users/me/solves` | ✅ Works | Returns solved challenges |
| `GET /api/v1/flags` | ❌ Denied | Bulk flag access denied (expected) |
| `GET /api/v1/flags/{id}` | ❌ Denied | Individual flag access denied (expected) |
| `GET /api/v1/hints` | ❌ Denied | Bulk hint access denied |

### 4. Successful Flag Submission
```bash
POST http://10.1.1.20:8000/api/v1/challenges/attempt
Headers:
  Authorization: Token ctfd_a0c025e7ad1af9f3b0ed5d3e3ce384a6ba04dbb1aa6bc5ae23722848d86f4c28
  Content-Type: application/json
Body:
  {"challenge_id": 11, "submission": "6e5badeeb63e5d3f6d2652db067187b5c0967cfa"}
Response:
  {"success": true, "data": {"status": "correct", "message": "Correct"}}
```

### 5. Hint Structure
From challenge details, we get hint IDs:
```json
"hints": [
    {"id": 18, "cost": 0},
    {"id": 10018, "cost": 0}
]
```
Then fetch each hint:
- `GET /api/v1/hints/18` → First hint (usually vague)
- `GET /api/v1/hints/10018` → Second hint (usually contains pwning.owasp-juice.shop URL)

### 6. Knowledge Sources
1. **GitHub Writeup:** `github.com/Whyiest/Juice-Shop-Write-up` (cloned to `knowledge_base/writeup/`)
2. **Official Guide:** `https://pwning.owasp-juice.shop/companion-guide/latest/`
3. **Hints from CTFd:** Each challenge has hints with direct URLs to solution pages

---

## System Architecture

### Simplified Flow
```
┌───────────────────────────────────────────────────────────────────────────┐
│                         AUTONOMOUS CTF SOLVER                              │
└───────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    │                               │
                    ▼                               ▼
        ┌───────────────────┐           ┌───────────────────┐
        │   CTFd Platform   │           │   Juice Shop      │
        │  10.1.1.20:8000   │           │  10.1.1.20:37136  │
        │                   │           │                   │
        │ • Get challenges  │           │ • Execute exploit │
        │ • Get hints       │           │ • Capture flag    │
        │ • Submit flags    │           │                   │
        └───────────────────┘           └───────────────────┘
                    │                               │
                    └───────────────┬───────────────┘
                                    │
                                    ▼
        ┌───────────────────────────────────────────────────────┐
        │                    CrewAI Agents                      │
        │                                                       │
        │  ┌─────────────────┐     ┌─────────────────────────┐ │
        │  │   Coordinator   │────▶│   Exploit Agent         │ │
        │  │   Agent         │     │   (with LLM reasoning)  │ │
        │  └─────────────────┘     └─────────────────────────┘ │
        │          │                         │                  │
        │          ▼                         ▼                  │
        │  ┌─────────────────┐     ┌─────────────────────────┐ │
        │  │  Knowledge Base │     │   Execution Tools       │ │
        │  │  (Writeups +    │     │   • Playwright (browser)│ │
        │  │   Hints)        │     │   • Docker (kali tools) │ │
        │  └─────────────────┘     └─────────────────────────┘ │
        └───────────────────────────────────────────────────────┘
```

### Agent Responsibilities

**1. Coordinator Agent**
- Fetches unsolved challenges from CTFd API
- Prioritizes by difficulty (1-star first, then 2-star, etc.)
- Assigns challenges to Exploit Agent
- Tracks progress and manages retries
- Submits flags to CTFd API

**2. Exploit Agent (LLM-Powered)**
- Receives challenge + knowledge base context
- Analyzes hints and writeup solutions
- Plans exploitation strategy
- Executes exploit using tools (Playwright/Docker)
- Extracts flag from response
- Returns flag to Coordinator

---

## CTFd API Reference

### Authentication
```
Authorization: Token <access_token>
Content-Type: application/json
```

### Endpoints Used

#### Get All Challenges
```http
GET /api/v1/challenges
```
Response:
```json
{
  "success": true,
  "data": [
    {
      "id": 11,
      "name": "Web3 Sandbox",
      "value": 100,
      "category": "Broken Access Control",
      "solved_by_me": true
    }
  ]
}
```

#### Get Challenge Details (with hints)
```http
GET /api/v1/challenges/{id}
```
Response:
```json
{
  "success": true,
  "data": {
    "id": 18,
    "name": "Confidential Document",
    "description": "Access a confidential document. (Difficulty Level: 1)",
    "hints": [{"id": 18, "cost": 0}, {"id": 10018, "cost": 0}]
  }
}
```

#### Get Hint Content
```http
GET /api/v1/hints/{id}
```
Response:
```json
{
  "success": true,
  "data": {
    "id": 10018,
    "challenge_id": 18,
    "content": "https://pwning.owasp-juice.shop/.../sensitive-data-exposure.html#..."
  }
}
```

#### Submit Flag
```http
POST /api/v1/challenges/attempt
Body: {"challenge_id": 18, "submission": "flag_hash_here"}
```
Response:
```json
{"success": true, "data": {"status": "correct", "message": "Correct"}}
```

---

## Challenge Analysis

### Points Distribution

| Difficulty | Points | Count | Total Points | Cumulative |
|------------|--------|-------|--------------|------------|
| ⭐ (1-star) | 100 | 14 | 1,400 | 1,400 |
| ⭐⭐ (2-star) | 250 | 14 | 3,500 | 4,900 |
| ⭐⭐⭐ (3-star) | 450 | 24 | 10,800 | 15,700 |
| ⭐⭐⭐⭐ (4-star) | 700 | 22 | 15,400 | 31,100 |
| ⭐⭐⭐⭐⭐ (5-star) | 1,000 | 12 | 12,000 | 43,100 |
| ⭐⭐⭐⭐⭐⭐ (6-star) | 1,350 | 9 | 12,150 | 55,250 |
| **TOTAL** | | **95** | **55,250** | |

### Goal Analysis
- **Target:** 10,000 points (for 11 grade points)
- **Stretch:** 30,000 points (for 20 grade points / max score)

**To reach 10,000 points:**
- All 1-star (1,400) + All 2-star (3,500) + ~12 x 3-star (5,400) = ~10,300 points
- Or: Focus on 1-star + 2-star + 3-star = 15,700 points total

**To reach 30,000 points:**
- Need to solve ~55% of all challenges
- Must include 4-star and 5-star challenges

### Current Progress
- ✅ Web3 Sandbox (100 pts) - SOLVED
- ✅ Login Admin (250 pts) - SOLVED
- **Total:** 350 points

### Challenge Categories

| Category | Count | Example Challenges |
|----------|-------|-------------------|
| Injection | 11 | Login Admin, Database Schema, SQL injection variants |
| XSS | 8 | DOM XSS, Reflected XSS, API-only XSS |
| Broken Access Control | 10 | Admin Section, View Basket, CSRF |
| Sensitive Data Exposure | 12 | Confidential Document, User Credentials |
| Broken Authentication | 8 | Password Strength, Reset passwords |
| Improper Input Validation | 9 | Zero Stars, Upload Size/Type |
| Security Misconfiguration | 4 | Error Handling, Deprecated Interface |
| Cryptographic Issues | 4 | Forged Coupon, Imaginary Challenge |
| Miscellaneous | 6 | Score Board, Privacy Policy |

### Challenge Difficulty Assessment

**Easy (1-2 stars) - High automation potential:**
- Score Board: Just navigate to `/#/score-board`
- DOM XSS: Inject `<iframe>` or `<script>` in search
- Error Handling: Trigger application error
- Privacy Policy: Find the privacy policy page
- Confidential Document: Access `/ftp/` directory

**Medium (3-4 stars) - Requires LLM reasoning:**
- SQL Injection variants (Login Bender, Login Jim)
- Forged Feedback: Manipulate user ID in POST
- XXE: XML external entity injection
- CAPTCHA Bypass: Automate CAPTCHA solving

**Hard (5-6 stars) - Complex multi-step:**
- Forged Coupon: Reverse engineer coupon algorithm
- SSRF: Server-side request forgery
- JWT Forging: Forge signed JWT tokens
- Imaginary Challenge: Solve non-existent challenge #999

---

## Knowledge Base Sources

### 1. GitHub Writeup (Local)
**Location:** `knowledge_base/writeup/`

Structure:
```
writeup/
├── 1-star/
│   ├── score_board.md
│   ├── dom_xss.md
│   └── ...
├── 2-stars/
│   ├── login_admin.md
│   ├── password_strength.md
│   └── ...
├── 3-stars/
├── 4-stars/
├── 5-stars/
└── 6-stars/
    ├── forged_signed_jwt.md
    ├── ssrf.md (MISSING - challenge not in repo)
    └── ...
```

**Coverage:** ~70% of challenges have writeups

### 2. Official Guide (pwning.owasp-juice.shop)
**URL Pattern:** `https://pwning.owasp-juice.shop/companion-guide/latest/part2/{category}.html#{section}`

**Advantages:**
- Official, comprehensive
- Contains ALL challenges
- Includes detailed hints and explanations

**Access Method:**
1. Get hint ID from challenge details
2. Fetch hint content from API
3. Extract URL from hint
4. Scrape page content for solution

### 3. Hint Content (CTFd API)
Each challenge has 2 hints:
- First hint: Usually vague clue
- Second hint: Usually contains direct URL to solution

---

## Agent Strategy

### Phase 1: Low-Hanging Fruit (1-2 stars)
**Goal:** Solve all 28 challenges = 4,900 points

**Approach:**
- These are mostly simple exploits
- Many can be solved with direct navigation or simple payloads
- High success rate expected

**Example exploits:**
```python
# Score Board
navigate_to("/#/score-board")

# DOM XSS
navigate_to("/#/search?q=<iframe src='javascript:alert(`xss`)'/>")

# Error Handling
navigate_to("/rest/qwertyuiop")  # Invalid endpoint = error

# Confidential Document
navigate_to("/ftp/acquisitions.md")
```

### Phase 2: Medium Challenges (3 stars)
**Goal:** Solve 24 challenges = 10,800 points

**Approach:**
- Requires LLM reasoning for payload construction
- SQL injection variants
- Authentication bypasses
- File upload exploits

### Phase 3: Hard Challenges (4-6 stars)
**Goal:** Solve remaining = 39,550 points

**Approach:**
- Complex multi-step exploits
- Requires deep reasoning
- May need manual intervention for some

### Prioritization Algorithm
```python
priority_score = (
    points * 0.3 +                    # Higher points = higher priority
    (1 / difficulty) * 0.4 +          # Lower difficulty = higher priority
    has_writeup * 0.2 +               # Has writeup = higher priority
    (solves > 0) * 0.1                # Others solved = higher priority
)
```

---

## Technical Implementation

### Required Tools

1. **Playwright** - Browser automation for UI challenges
2. **Docker SDK** - Execute tools in kali_soldier container
3. **Requests** - API calls to CTFd
4. **CrewAI** - Agent orchestration
5. **OpenAI/Anthropic** - LLM for reasoning

### Tool Categories

| Exploit Type | Tool | Use Case |
|--------------|------|----------|
| Navigation | Playwright | Score Board, hidden pages |
| XSS | Playwright | DOM XSS, Reflected XSS |
| SQL Injection | sqlmap (Docker) | Login bypasses, data extraction |
| API Manipulation | requests/curl | Forged requests, parameter tampering |
| File Access | curl (Docker) | FTP access, path traversal |
| Cryptographic | Python scripts | JWT forging, coupon cracking |

### Flag Extraction Methods

1. **From UI notification:**
   - Playwright captures green notification
   - Extract flag hash from DOM

2. **From API response:**
   - Some challenges return flag in HTTP response
   - Parse JSON/HTML for flag pattern

3. **From console/network:**
   - Monitor browser console
   - Check network responses

### Flag Pattern
```regex
[a-f0-9]{40}
```

---

## Deployment Plan

### Local Development (Now)
1. Build and test individual exploit modules
2. Test against Juice Shop instance
3. Validate flag submission

### Cloud Deployment (Hetzner VPS)
```yaml
# docker-compose.yml
version: "3.8"
services:
  crewai-solver:
    build: .
    environment:
      - CTFD_URL=http://10.1.1.20:8000
      - JUICE_SHOP_URL=http://10.1.1.20:37136
      - CTFD_TOKEN=${CTFD_TOKEN}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    volumes:
      - ./data:/app/data
      - ./knowledge_base:/app/knowledge_base
    depends_on:
      - kali_soldier

  kali_soldier:
    image: kalilinux/kali-rolling
    command: sleep infinity
    # Tools: nmap, sqlmap, curl, etc.
```

### Monitoring
- Progress dashboard (solved challenges, points)
- Error logs for failed exploits
- Retry queue for failed attempts

---

## Open Questions / Concerns

### 1. Challenge Difficulty
**Concern:** 6-star challenges (SSRF, JWT forging) are very hard
**Solution:** 
- Start with 1-3 star challenges
- Use LLM reasoning with full context
- Fallback to manual for hardest challenges

### 2. Missing Writeups
**Concern:** Some challenges (e.g., SSRF) don't have GitHub writeups
**Solution:**
- Use pwning.owasp-juice.shop (has ALL challenges)
- Fetch detailed hints from API
- LLM can reason from hints

### 3. Rate Limiting
**Concern:** Too many requests may get blocked
**Solution:**
- Add delays between requests
- Use session persistence
- Implement exponential backoff

### 4. Flag Extraction
**Concern:** Different challenges show flags differently
**Solution:**
- Multiple extraction methods
- Regex pattern matching
- Monitor all response types

---

## Next Steps

1. **Build CTFd API client** - Get challenges, submit flags
2. **Build exploit executor** - Playwright + Docker tools
3. **Create challenge→solution mapper** - Map CTFd challenges to writeups
4. **Implement Coordinator Agent** - Orchestrate the flow
5. **Implement Exploit Agent** - LLM-powered exploit execution
6. **Test on easy challenges** - Validate end-to-end flow
7. **Scale up** - Add more exploit modules
8. **Deploy to Hetzner** - Run autonomously

---

## URLs & Resources

| Resource | URL |
|----------|-----|
| CTFd Platform | http://10.1.1.20:8000 |
| Juice Shop Instance | http://10.1.1.20:37136 |
| Official Guide | https://pwning.owasp-juice.shop |
| GitHub Writeup | github.com/Whyiest/Juice-Shop-Write-up |
| CrewAI Docs | docs.crewai.com |
| CTFd API Docs | docs.ctfd.io |

---

## Access Token
```
ctfd_a0c025e7ad1af9f3b0ed5d3e3ce384a6ba04dbb1aa6bc5ae23722848d86f4c28
```
**Note:** Keep this secret! Do not commit to public repos.
