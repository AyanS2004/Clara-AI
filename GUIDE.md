# Clara AI - Complete Internal Guide

> **Purpose**: This document explains every part of the Clara AI project in plain language, assuming you have no prior knowledge. Use this as your internal reference.

---

## Table of Contents

1. [What is Clara AI?](#1-what-is-clara-ai)
2. [The Big Picture](#2-the-big-picture)
3. [How the Pipeline Works](#3-how-the-pipeline-works)
4. [Project Structure Explained](#4-project-structure-explained)
5. [Step-by-Step Setup](#5-step-by-step-setup)
6. [Step-by-Step Usage](#6-step-by-step-usage)
7. [Understanding Each Component](#7-understanding-each-component)
8. [Data Flow Walkthrough](#8-data-flow-walkthrough)
9. [Output Files Explained](#9-output-files-explained)
10. [Known Gaps & Limitations](#10-known-gaps--limitations)
11. [Troubleshooting](#11-troubleshooting)
12. [Debugging & Logs](#12-debugging--logs)
13. [Glossary](#13-glossary)

---

## 1. What is Clara AI?

### The Problem We're Solving

**Clara Answers** is a voice AI agent (think: smart phone answering service) for businesses like fire protection companies, HVAC contractors, and electricians. These businesses need:

- Someone to answer calls 24/7
- Distinguish emergencies from routine calls
- Route urgent calls to on-call technicians
- Take messages for non-urgent matters

### What This Project Does

When a new customer signs up for Clara Answers, two calls happen:

1. **Demo Call**: Sales rep talks to the customer, learns about their business (informal, exploratory)
2. **Onboarding Call**: Specialist confirms all the details (formal, precise)

**This project automates turning those call transcripts into a working AI agent configuration.**

Instead of a human manually:
- Reading through transcripts
- Typing out business hours, contact numbers, etc.
- Writing the AI's instructions

...this pipeline does it automatically.

### The "Zero-Cost" Constraint

Everything must be free:
- No paid APIs
- No subscriptions
- All tools are either free-tier or self-hosted

---

## 2. The Big Picture

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLARA AI PIPELINE                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   DEMO CALL              PIPELINE A                V1 OUTPUT     │
│   TRANSCRIPT    ──────►  (Extract &    ──────►    (Preliminary   │
│   (informal)             Generate)                 Config)       │
│                                                                  │
│                              │                                   │
│                              │                                   │
│                              ▼                                   │
│                                                                  │
│   ONBOARDING             PIPELINE B                V2 OUTPUT     │
│   TRANSCRIPT    ──────►  (Merge &      ──────►    (Final         │
│   (confirmed)            Update)                   Config)       │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Pipeline A: Demo → V1 (Preliminary)

- **Input**: Rough transcript from demo call
- **Process**: Extract what we can, flag what's unclear
- **Output**: First draft of agent configuration

### Pipeline B: Onboarding → V2 (Final)

- **Input**: Confirmed details from onboarding call
- **Process**: Update V1 with confirmed info, track changes
- **Output**: Production-ready agent configuration

---

## 3. How the Pipeline Works

### Step-by-Step Flow

```
1. TRANSCRIPT FILE (text)
        │
        ▼
2. EXTRACTION (find key information)
   ├── Try LLM first (smart AI reads transcript)
   └── Fall back to rules (pattern matching)
        │
        ▼
3. ACCOUNT MEMO (structured data)
   - Company name, hours, contacts, etc.
   - JSON format
        │
        ▼
4. AGENT SPEC (AI agent configuration)
   - System prompt (instructions for AI)
   - Voice settings
   - Transfer protocols
        │
        ▼
5. SAVED TO DISK
   outputs/accounts/{company}/v1/
```

### For V2 (Onboarding):

```
1. LOAD V1 MEMO
        │
        ▼
2. EXTRACT FROM ONBOARDING TRANSCRIPT
        │
        ▼
3. MERGE (V1 + new data = V2)
   - Update changed fields
   - Add new information
   - Keep unchanged fields
        │
        ▼
4. GENERATE CHANGELOG
   - What changed?
   - What was resolved?
        │
        ▼
5. SAVE V2 + CHANGELOG
   outputs/accounts/{company}/v2/
```

---

## 4. Project Structure Explained

```
E:\code\ClaraAI\
│
├── docker-compose.yml      # Runs n8n and Ollama in containers
├── requirements.txt        # Python packages needed
├── README.md              # Quick reference documentation
├── GUIDE.md               # This file (detailed guide)
├── CLAUDE.md              # Original project specification
│
├── docs/                  # Additional documentation
│   ├── RETELL_IMPORT_GUIDE.md     # How to import into Retell UI
│   └── WHISPER_TRANSCRIPTION.md  # How to transcribe audio with Whisper
│
├── scripts/               # ALL THE CORE CODE LIVES HERE
│   │
│   ├── main.py            # Command-line interface (CLI)
│   │                      # This is what you run!
│   │
│   ├── api_server.py      # REST API for n8n integration
│   │                      # Alternative to CLI
│   │
│   ├── web_dashboard.py   # FastAPI web UI dashboard (http://localhost:8080)
│   │
│   ├── transcribe_whisper.py  # Audio → text helper (Whisper)
│   │
│   ├── observability.py   # Logging, run summaries, metrics
│   │
│   ├── task_tracker.py    # Task tracker + Trello/mock webhook integrations
│   │
│   ├── extractor/         # STEP 1: Find info in transcripts
│   │   ├── __init__.py
│   │   ├── rule_extractor.py   # Pattern matching (regex)
│   │   └── llm_extractor.py    # AI-powered extraction
│   │
│   ├── generators/        # STEP 2: Create output files
│   │   ├── __init__.py
│   │   ├── account_memo.py     # Creates account_memo.json
│   │   └── agent_spec.py       # Creates agent_spec.json
│   │
│   ├── diff/              # STEP 3: Handle V1→V2 updates
│   │   ├── __init__.py
│   │   ├── merger.py           # Combines V1 + new data
│   │   └── changelog.py        # Tracks what changed
│   │
│   └── storage/           # STEP 4: Save/load files
│       ├── __init__.py
│       └── file_store.py       # File operations
│
├── tests/                 # Automated tests (pytest)
│   ├── test_rule_extractor.py
│   ├── test_llm_extractor.py
│   ├── test_merger.py
│   └── test_changelog.py
│
├── .github/
│   └── workflows/
│       └── ci.yml         # GitHub Actions CI (tests, lint, security)
│
├── templates/             # Templates for generating prompts
│   └── system_prompt.j2   # Jinja2 template for agent instructions
│
├── workflows/             # n8n workflow definitions
│   ├── demo_to_v1.json    # Pipeline A workflow
│   └── onboarding_to_v2.json  # Pipeline B workflow
│
├── data/                  # INPUT FILES GO HERE
│   └── transcripts/
│       ├── demo/          # Put demo transcripts here
│       │   └── sample_demo.txt
│       └── onboarding/    # Put onboarding transcripts here
│           └── sample_onboarding.txt
│
└── outputs/               # OUTPUT FILES APPEAR HERE
    └── accounts/
        └── {account_id}/  # One folder per customer
            ├── v1/        # Preliminary config
            │   ├── account_memo.json
            │   └── agent_spec.json
            └── v2/        # Final config
                ├── account_memo.json
                ├── agent_spec.json
                ├── changelog.json
                └── changelog.md
```

---

## 5. Step-by-Step Setup

### Prerequisites Checklist

- [ ] Python 3.9 or higher installed
- [ ] pip (Python package manager)
- [ ] Docker Desktop (optional, for LLM)
- [ ] Git (optional, for version control)

### Step 1: Open Terminal/Command Prompt

**Windows**: Press `Win + R`, type `cmd`, press Enter
**Or**: Open PowerShell

### Step 2: Navigate to Project

```bash
cd E:\code\ClaraAI
```

### Step 3: Install Python Dependencies

```bash
pip install -r requirements.txt
```

**What this installs:**
- `click` - For command-line interface
- `pydantic` - For data validation
- `Jinja2` - For template rendering
- `httpx` - For HTTP requests to Ollama
- `fastapi` - For REST API server

### Step 4: Verify Installation

```bash
python scripts/main.py --help
```

**Expected output:**
```
Usage: main.py [OPTIONS] COMMAND [ARGS]...

  Clara AI - Zero-Cost Automation Pipeline

Options:
  -o, --output-dir TEXT    Output directory
  -t, --template-dir TEXT  Template directory
  --no-llm                 Disable LLM extraction (rule-based only)
  -v, --verbose            Verbose output
  --help                   Show this message and exit.

Commands:
  batch-process       Process all demo and onboarding transcripts in batch.
  list-accounts       List all processed accounts.
  process-demo        Process a demo call transcript to generate v1...
  process-onboarding  Process an onboarding call transcript to generate...
  show-account        Show account details.
```

### Step 5 (Optional): Set Up LLM with Docker

**Only needed if you want smarter extraction. Skip if rule-based is enough.**

```bash
# Start Docker containers
docker-compose up -d

# Wait 30 seconds, then pull the AI model
docker exec clara-ollama ollama pull llama3:8b
```

**This takes 5-10 minutes and downloads ~4GB.**

### Step 6: Verify Setup Complete

```bash
# Test with sample file (uses rule-based extraction)
python scripts/main.py --no-llm process-demo data/transcripts/demo/sample_demo.txt
```

If this runs without errors and generates outputs under `outputs/accounts/`, your core CLI setup is working.

### Step 7: Run Tests (Recommended)

Run the automated test suite to verify extraction, merging, and changelog logic:

```bash
pytest
```

You should see all tests in `tests/` pass. For coverage:

```bash
pytest --cov=scripts
```

### Step 8 (Optional): Start the Web UI Dashboard

Start the web dashboard to browse accounts visually:

```bash
python scripts/web_dashboard.py
# Then open in your browser:
# http://localhost:8080
```

From the dashboard you can:
- See all accounts with V1/V2 status badges
- Click into an account to view its memo and agent spec
- View a rendered V1→V2 diff with highlighted changes

### Step 9 (Optional): Configure Whisper Transcription

If you have audio recordings instead of text transcripts, use the Whisper helper:

```bash
python scripts/transcribe_whisper.py --help
```

Then follow `docs/WHISPER_TRANSCRIPTION.md` for:
- Installing Whisper/faster-whisper
- Pointing the script at a folder of audio files
- Producing `.txt` transcripts into `data/transcripts/demo/` and `data/transcripts/onboarding/`

---

## 6. Step-by-Step Usage

### Scenario: Processing a New Customer

Let's say you have a new customer "Johnson Electric" and you have their demo call transcript.

#### Step 1: Save the Transcript

Save the transcript as a `.txt` file:
```
data/transcripts/demo/johnson_electric_demo.txt
```

#### Step 2: Run Pipeline A (Demo → V1)

```bash
python scripts/main.py --no-llm process-demo data/transcripts/demo/johnson_electric_demo.txt
```

**What happens:**
1. Reads the transcript file
2. Extracts company name, hours, contacts, etc.
3. Generates account memo (structured data)
4. Generates agent spec (AI instructions)
5. Saves everything to `outputs/accounts/johnson_electric/v1/`

**Output you'll see:**
```
==================================================
Demo Processing Complete!
==================================================
Account ID: johnson_electric
Version: v1
Extraction Method: rule

Output Files:
  - account_memo: outputs\accounts\johnson_electric\v1\account_memo.json
  - agent_spec: outputs\accounts\johnson_electric\v1\agent_spec.json

Questions/Unknowns:
  - Timezone not specified - defaulting to America/New_York
  - Full company name not confirmed
```

#### Step 3: Review V1 Output

Open and review the generated files:
```bash
# View account memo
type outputs\accounts\johnson_electric\v1\account_memo.json

# Or use Python for pretty printing
python -c "import json; print(json.dumps(json.load(open('outputs/accounts/johnson_electric/v1/account_memo.json')), indent=2))"
```

#### Step 4: After Onboarding Call

Once you have the onboarding call transcript, save it:
```
data/transcripts/onboarding/johnson_electric_onboarding.txt
```

#### Step 5: Run Pipeline B (Onboarding → V2)

```bash
python scripts/main.py --no-llm process-onboarding data/transcripts/onboarding/johnson_electric_onboarding.txt johnson_electric
```

**Note:** You must provide the account ID (`johnson_electric`) so it knows which V1 to update.

**Output:**
```
==================================================
Onboarding Processing Complete!
==================================================
Account ID: johnson_electric
Version: v2
Changes Applied: 5

Output Files:
  - account_memo: outputs\accounts\johnson_electric\v2\account_memo.json
  - agent_spec: outputs\accounts\johnson_electric\v2\agent_spec.json
  - changelog_json: outputs\accounts\johnson_electric\v2\changelog.json
  - changelog_md: outputs\accounts\johnson_electric\v2\changelog.md

Questions Resolved:
  - Timezone not specified - defaulting to America/New_York

Remaining Questions:
  - Coverage area boundaries still unclear
```

#### Step 6: Review Changelog

```bash
type outputs\accounts\johnson_electric\v2\changelog.md
```

This shows exactly what changed between V1 and V2.

### Optional: Review in the Web Dashboard

After running the CLI commands above, you can inspect results in the UI:

```bash
python scripts/web_dashboard.py
# Open http://localhost:8080
```

In the browser:
- Go to the accounts list to see all processed customers and their V1/V2 status.
- Click an account to:
  - View the `account_memo` and `agent_spec` in a friendly layout.
  - Open the V1→V2 diff view to see exactly which fields changed between demo and onboarding.

### Batch Processing Multiple Customers

If you have 5 demo transcripts and 5 onboarding transcripts:

```bash
python scripts/main.py --no-llm batch-process data/transcripts/demo data/transcripts/onboarding
```

**What happens:**
1. Processes all `.txt` files in demo folder → V1 for each
2. Tries to match onboarding files to accounts
3. Processes onboarding files → V2 for each

### Other Useful Commands

```bash
# List all processed accounts
python scripts/main.py list-accounts

# Show details for specific account
python scripts/main.py show-account johnson_electric --version v1
python scripts/main.py show-account johnson_electric --version v2

# Enable verbose logging
python scripts/main.py -v --no-llm process-demo transcript.txt
```

---

## 7. Understanding Each Component

### 7.1 Rule-Based Extractor (`rule_extractor.py`)

**What it does:** Finds information using pattern matching (regex).

**How it works:**
```python
# Example: Finding phone numbers
Pattern: \(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}
Matches: (555) 123-4567, 555-123-4567, 555.123.4567

# Example: Finding business hours
Pattern: (\d{1,2}(?::\d{2})?\s*(?:am|pm))\s*to\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm))
Matches: "8 AM to 5 PM", "9:00am to 6:00pm"
```

**What it extracts:**
- Company name (looks for "We're X" or "This is X")
- Business hours (time ranges)
- Phone numbers (various formats)
- Email addresses
- Physical addresses
- Timezone mentions
- Service types (fire, electrical, HVAC, etc.)
- Emergency keywords
- Contact names

**Limitations:**
- Only finds patterns it's programmed to look for
- Can miss context ("John" might be a customer, not a contact)
- Doesn't understand meaning, just patterns

### 7.2 LLM Extractor (`llm_extractor.py`)

**What it does:** Uses AI (Ollama) to read and understand the transcript.

**How it works:**
1. Sends transcript to local AI with instructions
2. AI returns structured JSON with extracted info
3. Falls back to rule-based if AI fails

**Example prompt sent to AI:**
```
Analyze this transcript and extract:
- company_name
- business_hours
- emergency_contacts
...
Only extract what's EXPLICITLY stated.
Return JSON format.
```

**Why it's better:**
- Understands context
- Can infer meaning
- Handles varied phrasing

**Limitations:**
- Requires Ollama running (4GB+ RAM)
- Slower than rules (~30-60 seconds)
- Can occasionally hallucinate (make up info)

### 7.3 Hybrid Extractor

**What it does:** Combines both methods.

**Strategy:**
1. Try LLM first (if available)
2. Always run rules for validation
3. Cross-check results
4. Use rules as fallback if LLM fails

### 7.4 Account Memo Generator (`account_memo.py`)

**What it does:** Takes extracted data and creates structured account memo.

**The Account Memo Structure:**
```json
{
  "account_id": "johnson_electric",        // Unique identifier
  "company_name": "Johnson Electric",       // Display name
  "business_hours": {                       // When they're open
    "days": ["Monday", "Friday"],
    "start": "8:00 AM",
    "end": "5:00 PM",
    "timezone": "America/New_York"
  },
  "office_address": "123 Main St",          // Physical location
  "services_supported": ["electrical"],     // What they do
  "emergency_definition": [                 // What counts as urgent
    "power outage",
    "electrical fire"
  ],
  "emergency_routing_rules": {              // Who to call for emergencies
    "contacts": [...],
    "order": [...],
    "fallback": "..."
  },
  "call_transfer_rules": {                  // How to transfer calls
    "timeout_seconds": 30,
    "retries": 2,
    "failure_message": "..."
  },
  "questions_or_unknowns": [                // Things to clarify
    "Timezone not confirmed"
  ],
  "version": "v1"
}
```

### 7.5 Agent Spec Generator (`agent_spec.py`)

**What it does:** Creates the AI agent's configuration.

**The Agent Spec Structure:**
```json
{
  "agent_name": "Clara - Johnson Electric",
  "voice_style": "Professional, clear...",
  "system_prompt": "You are Clara, an AI voice assistant...",  // THE BIG ONE
  "key_variables": {...},                   // Dynamic values
  "tool_invocation_placeholders": [...],    // Functions agent can call
  "call_transfer_protocol": "...",          // How to transfer
  "fallback_protocol": "...",               // What to do if transfer fails
  "version": "v1"
}
```

**The System Prompt** is the most important part - it's the complete instructions for how the AI should behave on calls.

### 7.6 Merger (`merger.py`)

**What it does:** Combines V1 data with onboarding updates.

**Merge Rules:**
- **Overwrite fields**: company_name, address, business_hours (new value wins)
- **Merge lists**: services, emergency_definitions (combine both)
- **Update contacts**: Match by phone number, update details
- **Preserve unchanged**: Keep V1 values if V2 doesn't update them

### 7.7 Changelog Generator (`changelog.py`)

**What it does:** Documents what changed between versions.

**Tracks:**
- Which fields changed
- Old value vs new value
- Why it changed
- Questions that got resolved
- New questions that arose

### 7.8 File Store (`file_store.py`)

**What it does:** Handles all file operations.

**Functions:**
- Save/load account memos
- Save/load agent specs
- Save changelogs (JSON + Markdown)
- List accounts
- List versions
- Delete accounts

---

## 8. Data Flow Walkthrough

### Complete Flow for Demo → V1

```
INPUT: data/transcripts/demo/acme_demo.txt
───────────────────────────────────────────

"Hi, we're ACME Fire Protection. We're open
Monday through Friday, 8 to 5 Eastern time.
For emergencies, call John at 555-1234..."

        │
        ▼

EXTRACTION (rule_extractor.py)
───────────────────────────────

Finds:
- company_name: "ACME Fire Protection"
- business_hours: {days: [Mon-Fri], start: 8, end: 5}
- timezone: "Eastern" → America/New_York
- phone: "555-1234"
- contact: "John"
- emergency_keywords: ["emergencies"]

        │
        ▼

ACCOUNT MEMO GENERATION (account_memo.py)
──────────────────────────────────────────

Creates structured JSON:
{
  "account_id": "acme_fire_protection",
  "company_name": "ACME Fire Protection",
  "business_hours": {...},
  "emergency_routing_rules": {
    "contacts": [
      {"name": "John", "phone": "(555) 123-4567"}
    ]
  },
  "questions_or_unknowns": [
    "John's role not specified"
  ]
}

        │
        ▼

AGENT SPEC GENERATION (agent_spec.py)
─────────────────────────────────────

Creates AI instructions:
{
  "agent_name": "Clara - ACME Fire Protection",
  "system_prompt": "You are Clara, an AI voice
    assistant for ACME Fire Protection...

    Business Hours: Monday-Friday, 8AM-5PM

    For emergencies, transfer to John at 555-1234..."
}

        │
        ▼

FILE STORAGE (file_store.py)
────────────────────────────

Saves to:
outputs/accounts/acme_fire_protection/v1/
├── account_memo.json
└── agent_spec.json
```

### Complete Flow for Onboarding → V2

```
INPUT: V1 memo + onboarding transcript
──────────────────────────────────────

V1 has: company="ACME Fire Protection"
        contacts=[John @ 555-1234]

Onboarding says: "Actually it's ACME Fire
Protection LLC. John Smith is the primary,
and add Sarah at 555-5678 as backup."

        │
        ▼

EXTRACTION
──────────

Finds:
- company_name: "ACME Fire Protection LLC"
- contact: "John Smith" (same phone)
- new_contact: "Sarah" @ "555-5678"

        │
        ▼

MERGER (merger.py)
──────────────────

Merge decisions:
- company_name: OVERWRITE → "ACME Fire Protection LLC"
- contacts[0]: UPDATE name "John" → "John Smith"
- contacts[1]: ADD Sarah

Result:
{
  "company_name": "ACME Fire Protection LLC",
  "emergency_routing_rules": {
    "contacts": [
      {"name": "John Smith", "phone": "(555) 123-4567"},
      {"name": "Sarah", "phone": "(555) 567-8000"}
    ]
  }
}

        │
        ▼

CHANGELOG GENERATION
────────────────────

{
  "changes": [
    {
      "field": "company_name",
      "type": "overwritten",
      "old_value": "ACME Fire Protection",
      "new_value": "ACME Fire Protection LLC"
    },
    {
      "field": "emergency_routing_rules.contacts",
      "type": "merged",
      "added": [{"name": "Sarah", ...}],
      "updated": [{"phone": "555-1234", "fields": ["name"]}]
    }
  ],
  "questions_resolved": ["John's role not specified"]
}

        │
        ▼

FILE STORAGE
────────────

outputs/accounts/acme_fire_protection/v2/
├── account_memo.json
├── agent_spec.json
├── changelog.json
└── changelog.md
```

---

## 9. Output Files Explained

### account_memo.json

**Purpose:** Structured business data about the customer.

**Who uses it:** Internal reference, input for agent spec generation.

**Key sections:**
```json
{
  // IDENTIFICATION
  "account_id": "unique_identifier",
  "company_name": "Customer Display Name",

  // OPERATIONS
  "business_hours": {
    "days": ["Monday", "Tuesday", ...],
    "start": "8:00 AM",
    "end": "5:00 PM",
    "timezone": "America/New_York"
  },
  "office_address": "Physical location",

  // SERVICES
  "services_supported": ["fire protection", "alarms"],

  // EMERGENCY HANDLING
  "emergency_definition": ["fire alarm", "sprinkler leak"],
  "emergency_routing_rules": {
    "contacts": [{name, phone, role, order}],
    "fallback": "What to do if no one answers"
  },

  // CALL HANDLING
  "call_transfer_rules": {
    "timeout_seconds": 30,
    "retries": 2,
    "failure_message": "Script if transfer fails"
  },

  // METADATA
  "questions_or_unknowns": ["Things to clarify"],
  "notes": "Additional context",
  "version": "v1",
  "created_at": "ISO timestamp"
}
```

### agent_spec.json

**Purpose:** Complete configuration for Retell AI agent.

**Who uses it:** Imported into Retell AI platform to create the agent.

**Key sections:**
```json
{
  // IDENTITY
  "agent_name": "Clara - Company Name",
  "voice_style": "Description of how to speak",

  // THE BRAIN - This is what the AI reads
  "system_prompt": "Complete instructions for the AI...",

  // DYNAMIC VALUES
  "key_variables": {
    "timezone": "America/New_York",
    "business_hours": {...},
    "emergency_routing": {...}
  },

  // CAPABILITIES
  "tool_invocation_placeholders": [
    {"name": "transfer_call", "description": "..."},
    {"name": "log_call_details", "description": "..."}
  ],

  // PROCEDURES
  "call_transfer_protocol": "Step-by-step transfer process",
  "fallback_protocol": "What to do when things fail",

  // VERSION
  "version": "v1"
}
```

### changelog.json / changelog.md

**Purpose:** Document what changed between V1 and V2.

**changelog.md example:**
```markdown
# Changelog: acme_fire_protection
## Version: v2

## Summary
Onboarding call updates: 2 field(s) were updated; 1 field(s) had items added.

## Changes

### company_name
- **Type:** overwritten
- **Old Value:** ACME Fire Protection
- **New Value:** ACME Fire Protection LLC
- **Reason:** Onboarding provided full legal name

### emergency_routing_rules.contacts
- **Type:** merged
- **Added:** Sarah (555-567-8000)
- **Reason:** Onboarding provided backup contact

## Questions Resolved
- John's full name now confirmed
```

---

## 10. Known Gaps & Limitations

### Current Limitations

| Limitation | Impact | Workaround |
|------------|--------|------------|
| **Rule-based extraction misses context** | May extract customer names as contacts | Review output, LLM helps |
| **Business hours parsing limited** | Complex schedules may not parse | Add to notes manually |
| **No direct audio ingestion** | Can't feed raw recordings directly into CLI | Use `scripts/transcribe_whisper.py` (see `docs/WHISPER_TRANSCRIPTION.md`) to create `.txt` transcripts first |
| **LLM requires 8GB+ RAM** | Won't run on small machines | Use `--no-llm` flag |
| **No Retell API integration** | Can't auto-deploy agents | Manual import required |
| **Basic file matching** | Batch may mismatch files | Use consistent naming |

### What's NOT Implemented

1. **Retell API Integration**
   - Outputs JSON specs only
   - Manual import to Retell required (see `docs/RETELL_IMPORT_GUIDE.md`)

2. **Managed external alerting**
   - Observability, run summaries, and mock webhooks are implemented
   - No third-party alerting/monitoring service is wired up by default

### Recommended Manual Review Points

After running the pipeline, always check:

1. **Company name** - Is it formatted correctly?
2. **Emergency contacts** - Are all contacts captured?
3. **Emergency definitions** - Are the right situations flagged?
4. **Business hours** - Days and times correct?
5. **Questions list** - What still needs clarification?

---

## 11. Troubleshooting

### "Module not found" Error

```
ModuleNotFoundError: No module named 'click'
```

**Fix:**
```bash
pip install -r requirements.txt
```

### "Ollama not available" Warning

```
WARNING - Ollama not available: Connection refused
```

**This is OK if using `--no-llm`.** To fix for LLM mode:

```bash
# Make sure Docker is running
docker-compose up -d

# Check Ollama is working
curl http://localhost:11434/api/tags
```

### "No v1 memo found" Error

```
ValueError: No v1 memo found for account: xyz
```

**Cause:** Trying to process onboarding before demo.

**Fix:** Process demo transcript first:
```bash
python scripts/main.py --no-llm process-demo demo_transcript.txt
```

### Output Directory Permission Error

```
PermissionError: [Errno 13] Permission denied
```

**Fix:**
```bash
# Create outputs directory manually
mkdir outputs\accounts

# Or run as administrator
```

### LLM Timeout

```
LLM request timed out
```

**Fix:** Increase timeout in code or use rule-based:
```bash
python scripts/main.py --no-llm process-demo transcript.txt
```

### Transcript Not Found

```
FileNotFoundError: Transcript not found
```

**Fix:** Check the path is correct:
```bash
# Use forward slashes or escaped backslashes
python scripts/main.py --no-llm process-demo "data/transcripts/demo/file.txt"
```

---

## 12. Debugging & Logs

This section covers observability, logging, and run summaries to help you debug and monitor the pipeline.

### Structured Logging

The pipeline supports two logging modes:

#### Human-Readable Mode (Default)
```bash
python scripts/main.py --no-llm process-demo transcript.txt
```
Output:
```
2024-01-15 10:30:45 [INFO] Starting demo processing
2024-01-15 10:30:46 [INFO][abc_fire][extraction] Extraction complete (1234ms)
2024-01-15 10:30:46 [INFO][abc_fire][generation] Agent spec generated
```

#### JSON Structured Mode
For log aggregation and parsing:
```bash
# Set environment variable
export CLARA_LOG_FORMAT=json
python scripts/main.py --no-llm process-demo transcript.txt
```
Output:
```json
{"timestamp": "2024-01-15T10:30:45", "level": "INFO", "message": "Starting demo processing", "operation": "demo_start"}
```

### Log Files

Logs are written to:
- Console: Always (human-readable by default)
- File: `outputs/runs/clara.log` (JSON format for parsing)

### Run Summaries

Each pipeline run generates a summary JSON:

```bash
# View latest run summary
python scripts/observability.py --latest

# View run history
python scripts/observability.py --history

# View specific run
python scripts/observability.py --run-id 20240115_103045
```

#### Summary File Structure

Location: `outputs/runs/run_YYYYMMDD_HHMMSS.json`

```json
{
  "run_id": "20240115_103045",
  "started_at": "2024-01-15T10:30:45",
  "completed_at": "2024-01-15T10:32:00",
  "status": "success",
  "pipeline": "batch",
  "total_accounts": 5,
  "successful": 5,
  "failed": 0,
  "skipped": 0,
  "total_duration_ms": 75000,
  "accounts": [
    {
      "account_id": "abc_fire",
      "status": "success",
      "version": "v1",
      "duration_ms": 15000,
      "output_files": ["outputs/accounts/abc_fire/v1/account_memo.json"],
      "questions_flagged": 3
    }
  ],
  "warnings": [],
  "errors": []
}
```

### Run History

The pipeline maintains a history of all runs:

Location: `outputs/runs/run_history.json`

```json
{
  "runs": [
    {
      "run_id": "20240115_103045",
      "status": "success",
      "pipeline": "batch",
      "total": 5,
      "successful": 5,
      "failed": 0,
      "duration_ms": 75000
    }
  ],
  "last_updated": "2024-01-15T10:32:00"
}
```

### Debugging Common Issues

#### 1. Check What Was Extracted

View the raw extraction results:
```bash
# Enable debug logging
export CLARA_LOG_LEVEL=DEBUG
python scripts/main.py --no-llm process-demo transcript.txt
```

Look for lines like:
```
[DEBUG][extraction] Phone numbers found: [(555) 123-4567, (555) 987-6543]
[DEBUG][extraction] Services detected: ['fire protection', 'security']
```

#### 2. Compare V1 vs V2

Use the diff endpoint in the dashboard:
```bash
# Start the dashboard
python scripts/web_dashboard.py

# Open http://localhost:8080/account/abc_fire/diff
```

Or via CLI:
```bash
python scripts/main.py show-account abc_fire --version v1
python scripts/main.py show-account abc_fire --version v2
```

#### 3. Check Task Tracker Status

View all tracked tasks:
```bash
cat outputs/tasks.json | python -m json.tool
```

Or the markdown summary:
```bash
cat outputs/TASKS.md
```

#### 4. Verify Extraction Confidence

The extraction results include confidence scores:
```json
{
  "confidence_scores": {
    "company_name": 0.8,
    "business_hours": 0.9,
    "emergency_contacts": 0.7
  }
}
```

Low confidence (<0.6) means the data might need manual review.

#### 5. Inspect Asana Mock Log

Even without real Asana integration, the mock log shows what would be sent:
```bash
cat outputs/asana_mock.json | python -m json.tool
```

### Log Levels

| Level | Use Case |
|-------|----------|
| DEBUG | Detailed extraction steps, regex matches |
| INFO | Normal operations, account processed |
| WARNING | Non-critical issues (missing optional field) |
| ERROR | Processing failures, exceptions |

### Metrics & Timing

The pipeline tracks timing for performance analysis:

```python
from scripts.observability import get_metrics

metrics = get_metrics()
print(metrics.get_summary())
```

Output:
```json
{
  "timing": {
    "extraction": {"count": 10, "avg_ms": 1500, "min_ms": 800, "max_ms": 3000},
    "generation": {"count": 10, "avg_ms": 200, "min_ms": 100, "max_ms": 400}
  },
  "counters": {
    "accounts_processed": 10,
    "questions_flagged": 15,
    "errors": 0
  }
}
```

### Web Dashboard Monitoring

Start the dashboard for visual monitoring:

```bash
python scripts/web_dashboard.py
# Open http://localhost:8080
```

Features:
- View all accounts and their V1/V2 status
- Drill into account details (memo, agent spec)
- View rendered diff between V1 and V2
- See questions flagged for each account

### Alerting (Optional)

For production use, configure the mock webhook to send to a real endpoint:

```bash
# Send run summaries to Slack/Discord/etc.
export MOCK_WEBHOOK_URL=https://hooks.slack.com/services/xxx

python scripts/main.py batch-process ...
```

---

## 13. Glossary

| Term | Definition |
|------|------------|
| **Account** | A customer/company in the system |
| **Account Memo** | Structured JSON with business data |
| **Agent Spec** | Configuration for Retell AI agent |
| **Changelog** | Document showing V1→V2 changes |
| **CLI** | Command Line Interface (text commands) |
| **Demo Call** | Initial sales call with customer |
| **Extraction** | Finding data in transcripts |
| **Hybrid Extraction** | LLM + rules combined |
| **LLM** | Large Language Model (AI) |
| **n8n** | Visual workflow automation tool |
| **Ollama** | Local LLM runner |
| **Onboarding Call** | Follow-up call to confirm details |
| **Pipeline A** | Demo → V1 process |
| **Pipeline B** | Onboarding → V2 process |
| **Regex** | Regular Expression (pattern matching) |
| **Retell AI** | Voice AI platform we're configuring |
| **Rule-based** | Pattern matching extraction |
| **System Prompt** | Instructions given to AI agent |
| **V1** | Preliminary version (from demo) |
| **V2** | Final version (from onboarding) |

---

## Quick Reference Card

### Essential Commands

```bash
# Process demo transcript
python scripts/main.py --no-llm process-demo path/to/demo.txt

# Process onboarding (requires existing V1)
python scripts/main.py --no-llm process-onboarding path/to/onboard.txt account_id

# Batch process all
python scripts/main.py --no-llm batch-process data/transcripts/demo data/transcripts/onboarding

# List accounts
python scripts/main.py list-accounts

# Show account details
python scripts/main.py show-account account_id --version v2
```

### File Locations

```
Transcripts go in:  data/transcripts/demo/
                    data/transcripts/onboarding/

Outputs appear in:  outputs/accounts/{account_id}/v1/
                    outputs/accounts/{account_id}/v2/
```

### Output Files

```
account_memo.json  → Business data (hours, contacts, services)
agent_spec.json    → AI configuration (system prompt, settings)
changelog.json     → What changed (machine readable)
changelog.md       → What changed (human readable)
```

---

*Last updated: March 2026*
*Clara AI Version: 1.0*
