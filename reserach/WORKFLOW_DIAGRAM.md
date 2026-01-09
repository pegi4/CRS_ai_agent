# System Workflow Diagrams

## Main Execution Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    SYSTEM STARTUP                                │
└─────────────────────────────────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   Coordinator Agent Initializes       │
        │   - Connect to CTFd (10.1.1.20:8000)   │
        │   - Fetch challenge list              │
        │   - Load knowledge base               │
        │   - Initialize state database         │
        └───────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   Prioritize Challenges               │
        │   (by points, difficulty, status)     │
        └───────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   For Each Challenge (Loop)            │
        └───────────────────────────────────────┘
                            │
                            ▼
    ┌───────────────────────────────────────────┐
    │   ASSIGN CHALLENGE TO EXPLOIT AGENT       │
    └───────────────────────────────────────────┘
                            │
        ┌───────────────────┴───────────────────┐
        │                                       │
        ▼                                       ▼
┌───────────────────┐              ┌───────────────────┐
│ Knowledge Base    │              │ Recon Agent       │
│ Agent             │              │ (if needed)       │
│ - Search docs     │              │ - Scan target     │
│ - Get solution    │              │ - Map endpoints   │
│ - Provide context │              │ - Find attack vec │
└───────────────────┘              └───────────────────┘
        │                                       │
        └───────────────────┬───────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   Exploit Agent                       │
        │   - Analyze challenge                 │
        │   - Plan exploit strategy             │
        │   - Execute via kali_soldier         │
        │   - Extract flag                      │
        └───────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   Flag Validator                      │
        │   - Validate format                   │
        │   - Check duplicates                  │
        │   - Store in database                 │
        └───────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   Flag Submission                     │
        │   Mode 1: Save to CSV (manual)       │
        │   Mode 2: Auto-submit via Playwright │
        └───────────────────────────────────────┘
                            │
                            ▼
        ┌───────────────────────────────────────┐
        │   Update State                        │
        │   - Mark challenge as solved          │
        │   - Update progress                   │
        │   - Log results                       │
        └───────────────────────────────────────┘
                            │
                            ▼
                    [Next Challenge]
```

## Exploit Agent Detailed Flow

```
┌──────────────────────────────────────┐
│   Exploit Agent Receives Challenge   │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Query Knowledge Base Agent         │
│   - Challenge name → solution guide  │
│   - Vulnerability type               │
│   - Exploit steps                    │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Analyze Target Application         │
│   - Identify vulnerable endpoint     │
│   - Understand application flow      │
│   - Plan attack vector               │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Construct Exploit Payload          │
│   - SQL injection payload            │
│   - XSS script                       │
│   - Authentication bypass            │
│   - etc.                             │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Execute via Docker SDK             │
│   container.exec_run("tool + payload")│
│   Examples:                          │
│   - sqlmap -u "url" --dbs           │
│   - curl "url?param=payload"        │
│   - nmap -sV target                 │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Parse Response                     │
│   - Extract flag                     │
│   - Identify error messages          │
│   - Detect success indicators        │
└──────────────────────────────────────┘
                │
                ▼
        ┌───────┴───────┐
        │               │
        ▼               ▼
   [Success]        [Failure]
        │               │
        │               └───► Retry with different approach
        │                       or escalate to Coordinator
        │
        ▼
┌──────────────────────────────────────┐
│   Return Flag to Coordinator         │
└──────────────────────────────────────┘
```

## Knowledge Base Indexing Flow

```
┌──────────────────────────────────────┐
│   Initial Knowledge Base Setup      │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Web Scraper                        │
│   - Crawl pwning.owasp-juice.shop   │
│   - Extract challenge pages          │
│   - Parse HTML content               │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Content Processing                 │
│   - Extract challenge name           │
│   - Extract solution steps           │
│   - Extract exploit payloads         │
│   - Extract code snippets            │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Create Embeddings                  │
│   - Use OpenAI/Anthropic embeddings  │
│   - Generate vector representations  │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Store in Vector Database           │
│   - Chroma/FAISS/Pinecone            │
│   - Index by challenge name          │
│   - Enable semantic search           │
└──────────────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────┐
│   Knowledge Base Ready               │
│   - Queryable by challenge name      │
│   - Semantic search enabled          │
│   - Context retrieval for agents     │
└──────────────────────────────────────┘
```

## Agent Communication Pattern

```
                    Coordinator Agent
                           │
                           │ (assigns challenge)
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
        ▼                  ▼                  ▼
   Exploit Agent    Exploit Agent    Exploit Agent
        │                  │                  │
        │ (queries)        │ (queries)        │ (queries)
        │                  │                  │
        └──────────────────┼──────────────────┘
                           │
                           ▼
                  Knowledge Base Agent
                           │
                           │ (provides context)
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
        ▼                  ▼                  ▼
   Exploit Agent    Exploit Agent    Exploit Agent
        │                  │                  │
        │ (executes)       │ (executes)       │ (executes)
        │                  │                  │
        └──────────────────┼──────────────────┘
                           │
                           ▼
                    Docker Container
                    (kali_soldier)
                           │
                           │ (network requests)
                           │
                           ▼
                    Juice Shop Target
                    (10.1.1.20:37136)
```
