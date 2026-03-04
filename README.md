# Clara AI - Zero-Cost Automation Pipeline

Convert demo call transcripts into Retell AI agent configurations (v1), then refine them with onboarding data (v2).

## Overview

Clara AI is an automation pipeline for **Clara Answers**, an AI-powered voice agent for service trade businesses (fire protection, HVAC, electrical, etc.). The pipeline:

1. **Pipeline A (Demo → V1)**: Extracts data from demo call transcripts to generate preliminary agent configurations
2. **Pipeline B (Onboarding → V2)**: Updates configurations with confirmed data from onboarding calls

## Features

- **Hybrid Extraction**: LLM-first (Ollama) with rule-based fallback
- **Zero-Cost**: All tools are free/self-hosted
- **Versioned Outputs**: Track changes between v1 and v2 with detailed changelogs
- **Batch Processing**: Process multiple transcripts at once (CLI or API)
- **Web Dashboard**: Process demo/onboarding transcripts, transcribe audio, browse accounts, and view V1→V2 diffs
- **n8n Integration**: Visual workflow orchestration with webhooks, also triggerable from the dashboard `Workflows (n8n)` page
- **Retell Integration**: Generates Retell-compatible `agent_spec.json` files with a manual import guide
- **Audio Transcription**: Whisper integration for audio-to-text (CLI and dashboard upload)
- **Task Tracking**: GitHub Issues, Trello, mock webhook, and Asana-mock integrations
- **Observability**: Structured logging, run summaries, and metrics
- **CI/CD**: GitHub Actions workflow for tests and linting

## Quick Start

### Prerequisites

- Python 3.9+
- Docker & Docker Compose (for n8n + Ollama)
- 8GB+ RAM (for local LLM)

### Installation

```bash
# Clone the repository
git clone https://github.com/your-repo/clara-ai.git
cd clara-ai

# Install Python dependencies
pip install -r requirements.txt

# Start Docker services (n8n + Ollama)
docker-compose up -d

# Pull the LLM model (first time only)
docker exec clara-ollama ollama pull llama3:8b
```

### Usage (CLI)

#### Process a Demo Transcript (Pipeline A)

```bash
python scripts/main.py process-demo data/transcripts/demo/company_demo.txt
```

Output:
- `outputs/accounts/<account_id>/v1/account_memo.json`
- `outputs/accounts/<account_id>/v1/agent_spec.json`

#### Process an Onboarding Transcript (Pipeline B)

```bash
python scripts/main.py process-onboarding data/transcripts/onboarding/company_onboarding.txt <account_id>
```

Output:
- `outputs/accounts/<account_id>/v2/account_memo.json`
- `outputs/accounts/<account_id>/v2/agent_spec.json`
- `outputs/accounts/<account_id>/v2/changelog.json`
- `outputs/accounts/<account_id>/v2/changelog.md`

#### Batch Processing

```bash
python scripts/main.py batch-process data/transcripts/demo data/transcripts/onboarding
```

#### List Processed Accounts

```bash
python scripts/main.py list-accounts
```

#### View Account Details

```bash
python scripts/main.py show-account <account_id> --version v2
```

### CLI Options

```
--output-dir, -o    Output directory (default: outputs/accounts)
--template-dir, -t  Template directory (default: templates)
--no-llm           Disable LLM extraction (rule-based only)
--verbose, -v      Enable verbose logging
```

### Web Dashboard (UI)

You can drive the entire pipeline from a browser without touching the CLI.

```bash
# Start the Clara operations dashboard (FastAPI)
python scripts/web_dashboard.py
```

Then open `http://localhost:8000` in your browser.

Key pages:

- **Dashboard**: High-level stats (accounts, v1/v2 status, pending tasks).
- **Audio → Transcript**: Upload demo/onboarding audio, transcribe with Whisper into `data/transcripts/...`.
- **Process Transcript**: Paste or upload transcripts for demo (v1) and onboarding (v2); generates memos, specs, and changelogs.
- **Accounts**: Browse accounts, view `account_memo` and `agent_spec`, view V1→V2 diff.
- **Workflows (n8n)**: Trigger the n8n Demo→V1 and Onboarding→V2 workflows via their webhooks from the UI.
- **Settings**: System health, integrations, and quick links to n8n and Retell.

## Project Structure

```
clara-ai/
├── docker-compose.yml      # n8n + Ollama containers
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── CLAUDE.md              # Project specification
├── docs/
│   ├── RETELL_IMPORT_GUIDE.md   # How to import agent_spec.json into Retell
│   └── N8N_WORKFLOW_GUIDE.md    # Detailed n8n + webhook usage
│
├── scripts/
│   ├── main.py            # CLI entry point + ClaraProcessor
│   ├── api_server.py      # FastAPI API for Clara + simple HTML dashboard
│   ├── web_dashboard.py   # Full internal operations dashboard (UI)
│   ├── transcribe_whisper.py  # Whisper audio→text helper
│   ├── observability.py   # Logging, run summaries, metrics
│   ├── task_tracker.py    # Task tracking and external integrations
│   ├── extractor/
│   │   ├── rule_extractor.py   # Regex-based extraction
│   │   └── llm_extractor.py    # Ollama-based extraction
│   ├── generators/
│   │   ├── account_memo.py     # Account memo generation
│   │   └── agent_spec.py       # Retell agent spec generation
│   ├── diff/
│   │   ├── merger.py           # v1 + updates → v2
│   │   └── changelog.py        # Diff generation
│   └── storage/
│       └── file_store.py       # JSON file operations
│
├── workflows/
│   ├── demo_to_v1.json        # n8n Pipeline A workflow
│   └── onboarding_to_v2.json  # n8n Pipeline B workflow
│
├── templates/
│   └── system_prompt.j2       # Jinja2 agent prompt template
│
├── data/
│   └── transcripts/
│       ├── demo/              # Demo call transcripts
│       └── onboarding/        # Onboarding call transcripts
│
└── outputs/
    └── accounts/
        └── <account_id>/
            ├── v1/
            │   ├── account_memo.json
            │   └── agent_spec.json
            └── v2/
                ├── account_memo.json
                ├── agent_spec.json
                ├── changelog.json
                └── changelog.md
```

## Output Schemas

### Account Memo (account_memo.json)

```json
{
  "account_id": "abc_fire_protection",
  "company_name": "ABC Fire Protection Services",
  "business_hours": {
    "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
    "start": "8:00 AM",
    "end": "5:00 PM",
    "timezone": "America/New_York"
  },
  "office_address": "123 Main Street, Springfield, IL 62701",
  "services_supported": ["fire protection", "sprinkler systems", "fire alarms"],
  "emergency_definition": ["fire alarm activation", "sprinkler leak"],
  "emergency_routing_rules": {
    "contacts": [
      {"name": "John Smith", "phone": "(555) 123-4567", "role": "Primary", "order": 1}
    ],
    "order": ["Contact 1: John Smith"],
    "fallback": "Leave voicemail, callback within 30 minutes"
  },
  "call_transfer_rules": {
    "timeout_seconds": 30,
    "retries": 2,
    "failure_message": "I apologize, but I couldn't reach anyone..."
  },
  "questions_or_unknowns": ["Coverage area not specified"],
  "version": "v1"
}
```

### Agent Spec (agent_spec.json)

```json
{
  "agent_name": "Clara - ABC Fire Protection",
  "voice_style": "Professional, clear, and confident...",
  "system_prompt": "You are Clara, an AI voice assistant...",
  "key_variables": {
    "timezone": "America/New_York",
    "business_hours": {...},
    "emergency_routing": {...}
  },
  "tool_invocation_placeholders": [
    {"name": "transfer_call", "description": "Transfer the call..."}
  ],
  "call_transfer_protocol": "...",
  "fallback_protocol": "...",
  "version": "v1"
}
```

### Changelog (changelog.json)

```json
{
  "version_info": {
    "from_version": "v1",
    "to_version": "v2",
    "generated_at": "2024-01-15T10:30:00Z"
  },
  "summary": "Onboarding call updates: 3 field(s) were updated...",
  "changes": [
    {
      "field": "company_name",
      "change_type": "overwritten",
      "description": "'company_name' was updated from ABC Fire to ABC Fire Protection Services"
    }
  ],
  "questions_resolved": ["Timezone not specified"],
  "statistics": {
    "total_changes": 5,
    "fields_affected": 4
  }
}
```

## n8n Workflows

Clara ships with ready-made n8n workflows that orchestrate the same pipelines via webhooks:

- `workflows/demo_to_v1.json` – **Pipeline A: Demo → V1**
- `workflows/onboarding_to_v2.json` – **Pipeline B: Onboarding → V2**

High-level flow:

- **Webhook Trigger** → **HTTP Request** to Clara API (`/api/process-demo` or `/api/process-onboarding`) → **Success/Error summaries** (plus optional GitHub/Asana/Trello nodes).

You can:

- Use the n8n UI (`http://localhost:5678`) to import and run these workflows.
- Or use the Clara dashboard **Workflows (n8n)** page, which triggers the production webhooks for you.

For exact webhook URLs and `Invoke-RestMethod` / `curl` examples, see:

- `docs/N8N_WORKFLOW_GUIDE.md`

## Configuration

### Environment Variables

Create a `.env` file:

```env
# Ollama Configuration
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=llama3:8b

# Output Configuration
OUTPUT_DIR=outputs/accounts
TEMPLATE_DIR=templates

# n8n Configuration (if using webhooks)
N8N_HOST=http://localhost:5678
```

### LLM Configuration

The default model is `llama3:8b`. To use a different model:

```python
from scripts.extractor import LLMConfig, HybridExtractor

config = LLMConfig(
    model="mistral:7b",
    base_url="http://localhost:11434",
    temperature=0.1
)
extractor = HybridExtractor(config)
```

### Disabling LLM (Rule-Based Only)

```bash
python scripts/main.py --no-llm process-demo transcript.txt
```

## Testing

```bash
# Run all tests
pytest

# Test extraction
python -c "from scripts.extractor import RuleBasedExtractor; print('OK')"

# Test with sample transcript
python scripts/main.py process-demo data/transcripts/demo/sample.txt
```

## Troubleshooting

### Ollama Not Available

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Restart Ollama container
docker-compose restart ollama

# Pull model again
docker exec clara-ollama ollama pull llama3:8b
```

### LLM Extraction Timeout

The default timeout is 120 seconds. For complex transcripts:

```python
config = LLMConfig(timeout=300.0)  # 5 minutes
```

### Memory Issues

If running out of memory with the LLM:
1. Use `--no-llm` flag for rule-based extraction
2. Use a smaller model: `ollama pull llama3:2b`
3. Reduce `max_tokens` in LLMConfig

## Zero-Cost Verification

| Component | Solution | Cost |
|-----------|----------|------|
| LLM | Ollama (local) | Free |
| Orchestration | n8n (self-hosted) | Free |
| Storage | JSON files | Free |
| Task Tracking | Local JSON + GitHub Issues | Free |
| Templates | Jinja2 | Free |

## Using the Dataset (5 Demo + 5 Onboarding)

### Step 1: Place Transcripts

Copy the provided transcripts to the data directories:

```bash
# Demo transcripts (5 files)
data/transcripts/demo/
├── company1_demo.txt
├── company2_demo.txt
├── company3_demo.txt
├── company4_demo.txt
└── company5_demo.txt

# Onboarding transcripts (5 files)
data/transcripts/onboarding/
├── company1_onboarding.txt
├── company2_onboarding.txt
├── company3_onboarding.txt
├── company4_onboarding.txt
└── company5_onboarding.txt
```

### Step 2: Run Batch Processing

```bash
python scripts/main.py --no-llm batch-process data/transcripts/demo data/transcripts/onboarding
```

### Step 3: Review Outputs

All outputs will be in `outputs/accounts/`:
- Each account gets a folder with `v1/` and `v2/` subdirectories
- Task tracking summary at `outputs/TASKS.md`

### File Matching

The batch processor matches demo to onboarding files by:
1. Explicit mapping file (if provided with `--mapping`)
2. Filename similarity (e.g., `acme_demo.txt` matches `acme_onboarding.txt`)
3. Common prefixes after removing `demo_`/`onboarding_`

## Task Tracking

Every processed account creates a tracking task:

### Local Tracking (Always Active)

- Tasks stored in `outputs/tasks.json`
- Markdown summary at `outputs/TASKS.md`
- View with: `cat outputs/TASKS.md`

### GitHub Issues (Optional)

Enable GitHub issue creation:

```bash
export GITHUB_TOKEN=your_token_here
export GITHUB_REPO=owner/repo
```

Then tasks will also create GitHub issues with labels `clara-ai`, `v1`/`v2`.

## Retell AI Setup

Since Retell doesn't allow free programmatic agent creation, use manual import:

### Step 1: Get Your Agent Spec

After processing, find your agent spec:
```bash
cat outputs/accounts/<account_id>/v2/agent_spec.json
```

### Step 2: Import to Retell

See [docs/RETELL_IMPORT_GUIDE.md](docs/RETELL_IMPORT_GUIDE.md) for detailed steps to:
1. Create a Retell account
2. Create a new agent
3. Copy the `system_prompt` to Retell's instruction field
4. Configure voice and transfer settings
5. Test the agent

## Known Limitations

| Limitation | Workaround |
|------------|------------|
| No audio transcription | Use Whisper locally or provide text transcripts |
| No Retell API integration | Manual import (see guide) |
| Rule-based extraction less accurate | Enable LLM with Ollama |
| No web UI | Use CLI or n8n dashboard |

## Production Improvements

With production access, these enhancements would be implemented:

### 1. Retell API Integration
```python
# Auto-create and update agents via API
retell_client.agents.create(agent_spec)
retell_client.agents.update(agent_id, agent_spec_v2)
```

### 2. Whisper Audio Transcription
```python
# Process audio files directly
whisper_model = whisper.load_model("base")
transcript = whisper_model.transcribe(audio_path)
```

### 3. Database Storage (Supabase)
```python
# Replace file storage with Supabase
supabase.table("accounts").insert(account_memo)
supabase.table("agent_specs").insert(agent_spec)
```

### 4. Real-time Task Tracking (Asana API)
```python
# Create Asana tasks automatically
asana_client.tasks.create({
    "name": f"Review {account_id}",
    "projects": [onboarding_project_id]
})
```

### 5. Webhook Notifications
```python
# Notify on completion
requests.post(slack_webhook, json={"text": f"V2 ready: {account_id}"})
```

### 6. Web Dashboard (Implemented!)

Start the dashboard:
```bash
python scripts/web_dashboard.py
# Open http://localhost:8080
```

Features:
- Account overview with v1/v2 status
- Drill into account memos and agent specs
- Rendered diff viewer between versions
- Questions flagged per account

### 7. Enhanced Extraction
- Fine-tuned local model for service trade domain
- Entity recognition for contacts, addresses
- Confidence scores with human review flags

### 8. Quality Assurance
- Automated prompt testing against scenarios
- Regression tests for extraction accuracy
- A/B testing for prompt variations

## Architecture Diagram

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Transcript    │────▶│    Extractor     │────▶│   Account Memo  │
│   (Demo/Onb)    │     │  (LLM + Rules)   │     │     (JSON)      │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                                          │
                                                          ▼
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Task Tracker   │◀────│   Agent Spec     │◀────│    Generator    │
│ (JSON/GitHub)   │     │     (JSON)       │     │   (Jinja2)      │
└─────────────────┘     └──────────────────┘     └─────────────────┘
                                │
                                ▼
                        ┌──────────────────┐
                        │  Retell Import   │
                        │    (Manual)      │
                        └──────────────────┘
```

## Audio Transcription

If you have audio recordings instead of transcripts, use Whisper:

```bash
# Install Whisper
pip install faster-whisper

# Transcribe audio files
python scripts/transcribe_whisper.py --input audio/ --output data/transcripts/demo/
```

See [docs/WHISPER_TRANSCRIPTION.md](docs/WHISPER_TRANSCRIPTION.md) for details.

## Testing

Run the test suite:

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=scripts --cov-report=term-missing
```

## Run Summaries

View pipeline run history:

```bash
# Latest run
python scripts/observability.py --latest

# Run history
python scripts/observability.py --history
```

## License

MIT License - See LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request
