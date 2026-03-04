# Clara AI - Zero-Cost Automation Pipeline

## Project Overview

Build an automation workflow that converts demo call transcripts into preliminary Retell AI agent configurations, then updates those agents based on onboarding call data.

**Clara Answers** is an AI-powered voice agent built on Retell that handles inbound calls for service trade businesses (fire protection, sprinkler/alarm contractors, electrical, HVAC, facility maintenance).

## Core Pipelines

### Pipeline A: Demo Call → Preliminary Agent (v1)
**Input:** Demo call recording or transcript

**Output:**
- Extracted structured account memo (JSON)
- Preliminary Retell agent configuration (prompt + settings)
- Stored artifact in repository
- Task tracker item (Asana or free alternative)

### Pipeline B: Onboarding → Agent Modification (v2)
**Input:** Onboarding call recording or form submission

**Output:**
- Updated structured account memo (diff/patch)
- Updated Retell agent configuration
- Versioned changes (v1 → v2)
- Clear changelog

## Hard Constraints (Non-Negotiable)

1. **Zero spend** - No paid plans, credits, subscriptions, or addons
2. **Free-tier only** tools and services
3. If a platform requires payment for API access:
   - Provide a mocked integration layer, OR
   - Provide a reproducible alternative using open tools
4. Solution must be reproducible

## Tech Stack Options

### Automation Orchestrator (choose one)
- **n8n** (self-host via Docker, free) - PREFERRED
- Make (free tier) / Zapier (free tier) - only if within free limits
- Langflow (optional for extraction/agent config generation)

### Storage (choose one)
- Local JSON files in GitHub repo
- Google Sheets (free)
- Airtable free tier
- **Supabase free tier** (preferred)
- SQLite locally

### Transcript Handling
- Use provided transcripts directly if available
- For audio-only: Whisper (local, open-source) or accept transcripts as input

### LLM Usage (Must Be Zero-Cost)
- Local open-source LLM, OR
- Rule-based extraction + templating without paid LLM calls
- If using external LLM API, must document how it stays zero-cost

### Retell Integration
- Create Retell account (free tier if possible)
- If free API access unavailable: output "Retell Agent Spec JSON" with manual import instructions

## Required Output Schemas

### 1. Account Memo JSON (per account)
```json
{
  "account_id": "",
  "company_name": "",
  "business_hours": {
    "days": [],
    "start": "",
    "end": "",
    "timezone": ""
  },
  "office_address": "",
  "services_supported": [],
  "emergency_definition": [],
  "emergency_routing_rules": {
    "contacts": [],
    "order": [],
    "fallback": ""
  },
  "non_emergency_routing_rules": {},
  "call_transfer_rules": {
    "timeout_seconds": 0,
    "retries": 0,
    "failure_message": ""
  },
  "integration_constraints": [],
  "after_hours_flow_summary": "",
  "office_hours_flow_summary": "",
  "questions_or_unknowns": [],
  "notes": ""
}
```

### 2. Retell Agent Draft Spec (per account)
```json
{
  "agent_name": "",
  "voice_style": "",
  "system_prompt": "",
  "key_variables": {
    "timezone": "",
    "business_hours": {},
    "address": "",
    "emergency_routing": {}
  },
  "tool_invocation_placeholders": [],
  "call_transfer_protocol": "",
  "fallback_protocol": "",
  "version": "v1"
}
```

### 3. Changelog Format
Track what changed between v1 and v2 with clear reasoning.

## Prompt Hygiene Requirements

### Business Hours Flow
1. Greeting
2. Ask purpose
3. Collect name and number
4. Transfer or route
5. Fallback if transfer fails
6. Confirm next steps
7. "Anything else?"
8. Close call

### After-Hours Flow
1. Greeting
2. Ask purpose
3. Confirm emergency
4. If emergency: collect name, number, address immediately
5. Attempt transfer
6. If transfer fails: apologize, assure follow-up
7. If non-emergency: collect details, confirm follow-up during business hours
8. "Anything else?"
9. Close

### Critical Rules
- Do NOT ask too many questions - only collect what's needed for routing/dispatch
- Do NOT mention "function calls" or tools to the caller
- Include clear call transfer protocol and transfer-fail protocol

## Data Handling Principles

### Demo Call (v1) - Exploratory
- Extract only what is **explicitly stated**
- Do NOT invent missing configuration details
- Flag missing info in `questions_or_unknowns`
- Demo calls give directional understanding, not final specs

### Onboarding Call (v2) - Operational
- Override/refine demo assumptions with confirmed data
- Preserve version history
- Clearly log all changes
- Avoid overwriting unrelated fields
- Resolve conflicts logically and explicitly

## Directory Structure
```
/
├── workflows/           # n8n exports or equivalent
├── outputs/
│   └── accounts/
│       └── <account_id>/
│           ├── v1/
│           └── v2/
├── scripts/             # Helper scripts if any
├── changelog/           # Per-account changelog files
└── README.md
```

## Evaluation Rubric (100 points)

### A) Automation and Reliability (35 pts)
- Runs end-to-end on all 10 files
- Clean retries, no manual babysitting
- Clear failure handling

### B) Data Quality and Prompt Quality (30 pts)
- Correct extraction without inventing facts
- Prompts follow required conversation hygiene
- Transfer and fallback logic is solid

### C) Engineering Quality (20 pts)
- Clean architecture, reusable modules
- Sensible data schema, versioning
- Good logs and debuggability

### D) Documentation and Reproducibility (15 pts)
- Runnable from README
- Clear setup instructions
- Clear outputs and file structure

### Bonus Points
- Simple UI or dashboard
- Diff viewer for v1 vs v2
- Batch processing and summary metrics

## Submission Requirements

1. **GitHub Repository** containing:
   - `/workflows` - n8n exports or equivalent
   - `/outputs/accounts/<account_id>/v1` and `v2`
   - `/scripts` - if any
   - `/README.md`
   - `/changelog` - per-account changelog files

2. **Loom Video (3-5 minutes)**:
   - Show workflow running on at least 1 demo + 1 onboarding pair
   - Show generated outputs
   - Show how agent v1 becomes v2

## Dataset
- 5 demo call recordings/transcripts
- 5 onboarding call recordings/transcripts
- Workflow must process all 10 files and generate outputs per account

## Ethics
- No customer personal data beyond dataset
- Treat recordings/transcripts as confidential
- Do not publish raw recordings publicly

## Key Success Criteria

The pipeline should feel like a **small internal product**, not a one-off script:
- Structured
- Versioned
- Repeatable
- Robust
- Minimal manual work
- Good judgment and taste

## What This Tests

- Systems thinking
- Ability to work with ambiguity
- Automation design and execution
- Practical engineering skills (APIs, webhooks, JSON, prompt templating, deployment)
- Resourcefulness (zero-cost constraint)
- Documentation and clarity
