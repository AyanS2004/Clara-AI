# Clara AI – n8n & API Workflow Guide

This guide explains how to run the **full Clara pipeline** using:

- **n8n** as the automation orchestrator
- The **Clara API server** (FastAPI)
- **Ollama** (optional, for LLM extraction)

It’s the companion to `GUIDE.md`, `RETELL_IMPORT_GUIDE.md`, and `WHISPER_TRANSCRIPTION.md`, but focused on the **end‑to‑end workflow automation story**.

---

## 1. Overview – What n8n Does Here

Clara already has a Python CLI and a web dashboard. n8n adds a **workflow layer** on top:

- **Pipeline A – Demo → V1**
  - Triggered by an **n8n Webhook**.
  - Calls the Clara API: `POST /api/process-demo`.
  - Returns a JSON result and renders a success/error summary in n8n.

- **Pipeline B – Onboarding → V2**
  - Also triggered by an **n8n Webhook**.
  - Calls the Clara API: `POST /api/process-onboarding`.
  - Returns v2 outputs and changelog; n8n renders a summary and can fan out to task tools (GitHub, Asana, Trello, etc., if enabled).

The official workflow exports live in:

- `workflows/demo_to_v1.json`
- `workflows/onboarding_to_v2.json`

---

## 2. Prerequisites

Before using n8n with Clara:

- **Installed**
  - Docker & Docker Compose
  - Python 3.9+
  - `pip` and a working virtualenv (`.venv`) for this repo

- **From the project root** (`E:\code\ClaraAI` in examples below):

```bash
pip install -r requirements.txt
pip install fastapi uvicorn
# Optional, for LLM extraction:
pip install "httpx>=0.23"
```

> Whisper installation is covered in `docs/WHISPER_TRANSCRIPTION.md`. You only need Whisper if you want **audio → transcript** inside Clara; n8n itself does not depend on it.

---

## 3. Start the Core Services

### 3.1 Start n8n and Ollama (Docker)

From the project root:

```bash
docker compose up -d
```

This starts:

- `clara-n8n` at `http://localhost:5678`
- `clara-ollama` at `http://localhost:11434` (LLM backend for extraction, optional)

You may see a warning about the `version` field in `docker-compose.yml`; it is safe to ignore.

#### (Optional) Pull the LLM model

If you want to enable **LLM-based extraction** instead of pure regex rules:

```bash
docker exec clara-ollama ollama pull llama3:8b
```

If this fails due to network/firewall issues, you can still run the pipeline in **rule‑only mode** using the CLI (`--no-llm` flag). The n8n workflows themselves do not depend directly on Ollama; they simply hit the Clara API, which can be configured to use or skip the LLM.

### 3.2 Start the Clara API Server (FastAPI)

In a separate terminal:

```bash
cd E:\code\ClaraAI
.\.venv\Scripts\activate   # or source .venv/bin/activate on macOS/Linux

uvicorn scripts.api_server:app --host 0.0.0.0 --port 8000 --reload
```

This exposes the API endpoints used by n8n:

- `POST http://host.docker.internal:8000/api/process-demo`
- `POST http://host.docker.internal:8000/api/process-onboarding`

> **Important:** Leave this terminal running while you test the workflows.

---

## 4. Log into n8n and Import Workflows

### 4.1 Open n8n

Navigate to:

```text
http://localhost:5678
```

Log in with the credentials defined in `docker-compose.yml`:

- **User:** `admin`
- **Password:** `clara2024`

### 4.2 Import the Clara Workflows

In the n8n UI:

1. Click the **Workflows** menu.
2. Choose **Import from File**.
3. Select `workflows/demo_to_v1.json`.
4. Repeat for `workflows/onboarding_to_v2.json`.

You should now see:

- **Clara AI – Demo to V1 Pipeline**
- **Clara AI – Onboarding to V2 Pipeline**

Each workflow uses a **Webhook Trigger → HTTP Request (to Clara API) → summaries** pattern.

---

## 5. Running Pipeline A (Demo → V1) via n8n

### 5.1 Prepare a Demo Transcript

Use either:

- The sample file:  
  `data/transcripts/demo/sample_demo.txt`
- Or your own transcript saved under `data/transcripts/demo/your_demo.txt`.

The path you pass into the API is **relative to the project root**, e.g.:

```text
data/transcripts/demo/sample_demo.txt
```

### 5.2 Trigger the Demo Workflow (Test Mode)

1. Open **Clara AI – Demo to V1 Pipeline** in n8n.
2. Click the **Webhook Trigger** node.
3. Copy the **Test URL**, which looks like:

   ```text
   http://localhost:5678/webhook-test/clara-demo-webhook
   ```

4. Click the orange **Execute workflow** button at the bottom of the canvas.  
   n8n now waits for one call to that Test URL.

5. From a PowerShell or terminal on your host, send a GET request with query parameters:

   ```powershell
   $url = "http://localhost:5678/webhook-test/clara-demo-webhook" +
          "?transcript_path=data/transcripts/demo/sample_demo.txt" +
          "&account_id=sample_demo"

   Invoke-RestMethod -Uri $url -Method GET
   ```

   - `transcript_path`: the path to the demo transcript file.
   - `account_id`: the desired account ID (will become the folder name under `outputs/accounts/`).

6. Back in n8n, you should see:

   - `Webhook Trigger` node: green, “1 item”.
   - `Process Demo Transcript` node: green, if the API call succeeded.
   - `Check Success` → `Success Summary` node: green.

7. Click the **Success Summary** node and open its **Output** panel. You’ll see a markdown summary containing:

   - Account ID and version.
   - Extraction method (rule or hybrid).
   - Paths to `account_memo.json` and `agent_spec.json`.
   - Any `questions_or_unknowns`.

### 5.3 Where the Outputs Go

On disk you should now have:

```text
outputs/accounts/sample_demo/v1/account_memo.json
outputs/accounts/sample_demo/v1/agent_spec.json
```

These are the same files the CLI and web dashboard use, and they can be imported into Retell using `docs/RETELL_IMPORT_GUIDE.md`.

---

## 6. Running Pipeline B (Onboarding → V2) via n8n

### 6.1 Prepare an Onboarding Transcript

Use either:

- Sample onboarding file:  
  `data/transcripts/onboarding/sample_onboarding.txt`
- Or your own transcript saved under `data/transcripts/onboarding/your_onboarding.txt`.

### 6.2 Trigger the Onboarding Workflow (Test Mode)

1. Open **Clara AI – Onboarding to V2 Pipeline** in n8n.
2. Click the **Webhook Trigger** node.
3. Copy the **Test URL**, e.g.:

   ```text
   http://localhost:5678/webhook-test/clara-onboarding-webhook
   ```

4. Click **Execute workflow** to arm the webhook.
5. From your terminal, send a GET request with **both** required fields:

   ```powershell
   $url = "http://localhost:5678/webhook-test/clara-onboarding-webhook" +
          "?transcript_path=data/transcripts/onboarding/sample_onboarding.txt" +
          "&account_id=sample_demo"   # must match the existing v1 account ID

   Invoke-RestMethod -Uri $url -Method GET
   ```

6. In n8n you should see:

   - `Process Onboarding Transcript` (HTTP Request) succeeds.
   - `Check Success` routes to **Success Summary**.
   - The **Generate Diff Summary** node produces a quick textual summary of the changelog.

### 6.3 V2 Outputs and Changelog

On disk:

```text
outputs/accounts/sample_demo/v2/account_memo.json
outputs/accounts/sample_demo/v2/agent_spec.json
outputs/accounts/sample_demo/v2/changelog.json
outputs/accounts/sample_demo/v2/changelog.md
```

In n8n’s **Success Summary** / **Generate Diff Summary** nodes you can see:

- Number of changes applied.
- Questions resolved vs new questions.
- A short impact summary if available.

---

## 7. Using Production Webhooks (Optional)

The steps above use **Test URLs** (`/webhook-test/...`), which only accept one call after clicking **Execute workflow**.

For always‑on behavior:

1. Set the workflow **Active** (toggle at the top of the canvas).
2. Use the **Production URL** instead, which looks like:

   ```text
   http://localhost:5678/webhook/clara-demo-webhook
   ```

3. Send the same parameters to this URL (GET or POST, depending on your Webhook node configuration).

This is how you would integrate Clara into an external system that posts call metadata or file paths directly into n8n.

---

## 8. Interaction with Ollama & LLM Extraction

The n8n workflows are **API clients**; they don’t know whether Clara is using LLMs or only regex rules. That decision is made inside the **ClaraProcessor** and the API server:

- In `scripts/api_server.py`, the processor is initialized with `llm_enabled=True` by default.
- The processor will:
  - Use **Ollama** (`llama3:8b`) if it is available and reachable.
  - Fall back to **rule-based extraction** if LLM is disabled or fails.

If you want to guarantee rule‑only behavior (for example, on a low‑resource laptop or offline machine), you can:

- Use the CLI with `--no-llm` (see `GUIDE.md`).
- Or adjust the `llm_enabled` flag in `scripts/api_server.py` before running `uvicorn`.

From n8n’s perspective, nothing changes—the JSON response from `/api/process-demo` and `/api/process-onboarding` always includes an `extraction_method` field so you know which path was used.

---

## 9. Troubleshooting Cheatsheet

**Webhook returns 404 / “not registered”**
- You called the **Test URL** without first clicking **Execute workflow**,  
  or the Webhook node method (GET vs POST) doesn’t match your request.

**`Process Demo Transcript` or `Process Onboarding Transcript` node is red**
- API server (`uvicorn scripts.api_server:app …`) is not running.
- Or the transcript path is wrong; check the error message:
  - `404 Transcript not found: ...` → fix `transcript_path`.
  - `ECONNREFUSED host.docker.internal:8000` → start API server or check port.

**Onboarding fails with “field required”**
- You didn’t include `account_id` in the webhook request.
- Or `account_id` does not correspond to an existing v1 memo under `outputs/accounts/`.

**LLM/Ollama not working**
- `ollama pull` failed due to network; run in rule‑only mode.
- The workflows still function because extraction falls back to regex rules.

---

## 10. What to Show in a Demo / Loom Video

For a concise walkthrough:

1. Start **Docker** (n8n + Ollama) and **uvicorn API server**.
2. Show `data/transcripts/demo/sample_demo.txt` and `data/transcripts/onboarding/sample_onboarding.txt`.
3. In n8n:
   - Trigger **Demo → V1** via Webhook and show the Success Summary.
   - Briefly open `outputs/accounts/<account_id>/v1/agent_spec.json`.
4. Trigger **Onboarding → V2** via Webhook and show:
   - The V2 Success Summary and diff summary.
   - The generated `v2/agent_spec.json` and `v2/changelog.md`.
5. Mention that the **same outputs** can be imported into Retell using `docs/RETELL_IMPORT_GUIDE.md`.

This ties together **n8n**, the **Clara API**, **LLM/rule extraction**, and the **Retell agent spec** into one coherent story.

