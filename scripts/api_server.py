#!/usr/bin/env python3
"""
Clara AI - API Server with Dashboard UI

Provides REST endpoints for the n8n workflows and a web dashboard.
Run with: uvicorn scripts.api_server:app --host 0.0.0.0 --port 8000 --reload
"""

import json
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any

try:
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import HTMLResponse
    from fastapi.staticfiles import StaticFiles
    from pydantic import BaseModel
except ImportError:
    print("Error: FastAPI and pydantic required. Install with: pip install fastapi uvicorn jinja2")
    sys.exit(1)

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ImportError:
    print("Error: Jinja2 required. Install with: pip install jinja2")
    sys.exit(1)

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.main import ClaraProcessor
from scripts.observability import RunTracker, get_run_tracker
from scripts.task_tracker import TaskTracker, get_tracker

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("clara-api")

# Initialize FastAPI app
app = FastAPI(
    title="Clara AI API",
    description="REST API for Clara AI automation pipeline with dashboard",
    version="1.0.0"
)

# Template configuration
BASE_DIR = Path(__file__).parent.parent
TEMPLATE_DIR = BASE_DIR / "templates"

jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=select_autoescape(['html', 'xml'])
)

# Initialize processor
processor = ClaraProcessor(
    output_dir="outputs/accounts",
    template_dir="templates",
    llm_enabled=True
)

# Initialize run tracker
run_tracker = get_run_tracker("outputs/runs")

# Initialize task tracker
task_tracker = get_tracker("outputs")


# ============================================================================
# Request Models
# ============================================================================

class ProcessDemoRequest(BaseModel):
    """Request model for demo processing."""
    transcript_path: str
    account_id: Optional[str] = None


class ProcessOnboardingRequest(BaseModel):
    """Request model for onboarding processing."""
    transcript_path: str
    account_id: str


class BatchProcessRequest(BaseModel):
    """Request model for batch processing."""
    demo_dir: str
    onboarding_dir: str
    mapping: Optional[dict] = None
    use_llm: Optional[bool] = True


class TranscribeRequest(BaseModel):
    """Request model for audio transcription."""
    audio_path: str
    output_dir: str = "data/transcripts"
    model_size: str = "base"
    language: str = "en"


class BatchTranscribeRequest(BaseModel):
    """Request model for batch transcription."""
    input_dir: str
    output_dir: str = "data/transcripts"
    model_size: str = "base"
    language: str = "en"


# ============================================================================
# Helper Functions
# ============================================================================

def render_template(template_name: str, **context) -> HTMLResponse:
    """Render a Jinja2 template."""
    template = jinja_env.get_template(template_name)
    html = template.render(**context)
    return HTMLResponse(content=html)


def get_whisper_status() -> tuple:
    """Check if Whisper is available."""
    try:
        from scripts.transcribe_whisper import check_whisper_available
        return check_whisper_available()
    except ImportError:
        return False, "none"


def get_transcription_history() -> tuple:
    """Get transcription history from summary file."""
    summary_dirs = [
        Path("data/transcripts"),
        Path("data/transcripts/demo"),
        Path("data/transcripts/onboarding"),
    ]

    history = []
    summary = None

    for dir_path in summary_dirs:
        summary_file = dir_path / "_transcription_summary.json"
        if summary_file.exists():
            with open(summary_file, 'r') as f:
                data = json.load(f)
                if data.get("processed"):
                    history.extend(data["processed"])
                if summary is None or data.get("completed_at", "") > summary.get("completed_at", ""):
                    summary = data

    return history[-20:], summary  # Last 20 items


def calculate_run_stats() -> Dict:
    """Calculate run statistics."""
    history = run_tracker.get_history()
    runs = history.get("runs", [])

    if not runs:
        return {
            "total": 0,
            "successful": 0,
            "failed": 0,
            "avg_duration": 0
        }

    total = len(runs)
    successful = sum(1 for r in runs if r.get("status") == "success")
    failed = sum(1 for r in runs if r.get("status") == "failed")
    total_duration = sum(r.get("duration_ms", 0) for r in runs)

    return {
        "total": total,
        "successful": successful,
        "failed": failed,
        "avg_duration": total_duration / total if total > 0 else 0
    }


def get_run_chart_data() -> List[Dict]:
    """Get chart data for last 14 days."""
    history = run_tracker.get_history()
    runs = history.get("runs", [])

    # Group runs by date
    today = datetime.utcnow().date()
    date_counts = {}

    for i in range(14):
        date = today - timedelta(days=13-i)
        date_counts[str(date)] = {"successful": 0, "total": 0}

    for run in runs:
        run_date = run.get("started_at", "")[:10]
        if run_date in date_counts:
            date_counts[run_date]["total"] += 1
            if run.get("status") == "success":
                date_counts[run_date]["successful"] += 1

    # Convert to chart data
    max_total = max((d["total"] for d in date_counts.values()), default=1)
    chart_data = []

    for date, counts in date_counts.items():
        height = (counts["total"] / max_total * 100) if max_total > 0 else 0
        chart_data.append({
            "date": date,
            "successful": counts["successful"],
            "total": counts["total"],
            "height": max(height, 5) if counts["total"] > 0 else 0
        })

    return chart_data


# ============================================================================
# Dashboard Routes
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def root():
    """Redirect to dashboard."""
    return HTMLResponse(
        content='<meta http-equiv="refresh" content="0;url=/dashboard">',
        status_code=302
    )


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    """Main dashboard page."""
    # Get stats
    run_stats = calculate_run_stats()
    task_summary = task_tracker.get_summary()
    accounts = processor.file_store.list_accounts()

    # Calculate success rate
    success_rate = 0
    if run_stats["total"] > 0:
        success_rate = round(run_stats["successful"] / run_stats["total"] * 100)

    stats = {
        "accounts_count": len(accounts),
        "total_runs": run_stats["total"],
        "success_rate": success_rate,
        "pending_tasks": task_summary.get("pending", 0)
    }

    # Recent runs
    history = run_tracker.get_history()
    recent_runs = history.get("runs", [])[-5:][::-1]

    # Pending tasks
    pending_tasks = task_tracker.local.get_pending_tasks()[:5]

    # Chart data
    run_chart_data = get_run_chart_data()

    return render_template(
        "dashboard/index.html",
        active_page="dashboard",
        stats=stats,
        recent_runs=recent_runs,
        pending_tasks=pending_tasks,
        run_chart_data=run_chart_data,
        integrations=task_summary.get("integrations", {})
    )


@app.get("/dashboard/runs", response_class=HTMLResponse)
async def dashboard_runs():
    """Run history page."""
    run_stats = calculate_run_stats()
    history = run_tracker.get_history()
    runs = history.get("runs", [])[::-1]  # Reverse to show newest first
    latest_run = run_tracker.get_latest_summary()

    return render_template(
        "dashboard/runs.html",
        active_page="runs",
        summary=run_stats,
        runs=runs,
        latest_run=latest_run
    )


@app.get("/dashboard/batch", response_class=HTMLResponse)
async def dashboard_batch():
    """Batch processing page."""
    history = run_tracker.get_history()
    batch_runs = [r for r in history.get("runs", []) if r.get("pipeline") == "batch"][::-1][:10]

    return render_template(
        "dashboard/batch.html",
        active_page="batch",
        recent_runs=batch_runs
    )


@app.get("/dashboard/audio", response_class=HTMLResponse)
async def dashboard_audio():
    """Audio transcription page."""
    whisper_available, whisper_backend = get_whisper_status()
    history, summary = get_transcription_history()

    return render_template(
        "dashboard/audio.html",
        active_page="audio",
        whisper_available=whisper_available,
        whisper_backend=whisper_backend,
        transcription_history=history,
        transcription_summary=summary
    )


@app.get("/dashboard/tasks", response_class=HTMLResponse)
async def dashboard_tasks():
    """Tasks page."""
    summary = task_tracker.get_summary()
    all_tasks = task_tracker.local.tasks.get("tasks", [])
    pending_tasks = [t for t in all_tasks if t.get("status") == "pending"]
    completed_tasks = [t for t in all_tasks if t.get("status") == "completed"]

    return render_template(
        "dashboard/tasks.html",
        active_page="tasks",
        summary=summary,
        integrations=summary.get("integrations", {}),
        all_tasks=all_tasks,
        pending_tasks=pending_tasks,
        completed_tasks=completed_tasks
    )


@app.get("/dashboard/accounts", response_class=HTMLResponse)
async def dashboard_accounts():
    """Accounts listing page."""
    accounts = processor.file_store.list_accounts()
    account_data = []

    for account in accounts:
        versions = processor.file_store.list_versions(account)
        account_data.append({
            "account_id": account,
            "versions": versions
        })

    return render_template(
        "dashboard/base.html",
        active_page="accounts",
        content=f"""
        <div class="header"><h2>Accounts</h2></div>
        <div class="card">
            <table class="table">
                <thead><tr><th>Account ID</th><th>Versions</th><th>Actions</th></tr></thead>
                <tbody>
                {''.join(f'<tr><td>{a["account_id"]}</td><td>{", ".join(a["versions"])}</td><td><a href="/api/accounts/{a["account_id"]}" class="btn btn-sm btn-secondary">View</a></td></tr>' for a in account_data) or '<tr><td colspan="3" class="empty-state">No accounts yet</td></tr>'}
                </tbody>
            </table>
        </div>
        """
    )


@app.get("/dashboard/process", response_class=HTMLResponse)
async def dashboard_process():
    """Process transcript page."""
    return render_template(
        "dashboard/base.html",
        active_page="process",
        content="""
        <div class="header"><h2>Process Transcript</h2></div>
        <div class="card">
            <div class="card-header"><span class="card-title">Process Demo Transcript</span></div>
            <form id="demo-form" onsubmit="processDemo(event)">
                <div class="form-group">
                    <label class="form-label">Transcript Path</label>
                    <input type="text" class="form-input" id="demo-path" placeholder="data/transcripts/demo/call.txt" required>
                </div>
                <div class="form-group">
                    <label class="form-label">Account ID (optional)</label>
                    <input type="text" class="form-input" id="demo-account-id" placeholder="Auto-generated if empty">
                </div>
                <button type="submit" class="btn btn-primary">Process Demo</button>
            </form>
        </div>
        <div class="card">
            <div class="card-header"><span class="card-title">Process Onboarding Transcript</span></div>
            <form id="onboarding-form" onsubmit="processOnboarding(event)">
                <div class="form-group">
                    <label class="form-label">Transcript Path</label>
                    <input type="text" class="form-input" id="onboarding-path" placeholder="data/transcripts/onboarding/call.txt" required>
                </div>
                <div class="form-group">
                    <label class="form-label">Account ID</label>
                    <input type="text" class="form-input" id="onboarding-account-id" placeholder="Required - must match existing v1" required>
                </div>
                <button type="submit" class="btn btn-primary">Process Onboarding</button>
            </form>
        </div>
        <div class="card" id="result-card" style="display: none;">
            <div class="card-header"><span class="card-title">Result</span></div>
            <pre id="result-output" style="background: var(--bg); padding: 1rem; border-radius: 6px;"></pre>
        </div>
        <script>
        async function processDemo(e) {
            e.preventDefault();
            const path = document.getElementById('demo-path').value;
            const accountId = document.getElementById('demo-account-id').value;
            try {
                const res = await apiCall('/api/process-demo', 'POST', {
                    transcript_path: path,
                    account_id: accountId || null
                });
                document.getElementById('result-output').textContent = JSON.stringify(res, null, 2);
                document.getElementById('result-card').style.display = 'block';
                showAlert('Demo processed successfully', 'success');
            } catch (err) {
                showAlert('Error: ' + err.message, 'danger');
            }
        }
        async function processOnboarding(e) {
            e.preventDefault();
            const path = document.getElementById('onboarding-path').value;
            const accountId = document.getElementById('onboarding-account-id').value;
            try {
                const res = await apiCall('/api/process-onboarding', 'POST', {
                    transcript_path: path,
                    account_id: accountId
                });
                document.getElementById('result-output').textContent = JSON.stringify(res, null, 2);
                document.getElementById('result-card').style.display = 'block';
                showAlert('Onboarding processed successfully', 'success');
            } catch (err) {
                showAlert('Error: ' + err.message, 'danger');
            }
        }
        </script>
        """
    )


@app.get("/dashboard/settings", response_class=HTMLResponse)
async def dashboard_settings():
    """Settings page."""
    whisper_available, whisper_backend = get_whisper_status()
    summary = task_tracker.get_summary()

    return render_template(
        "dashboard/settings.html",
        active_page="settings",
        llm_available=processor.extractor.llm_extractor.is_available,
        whisper_available=whisper_available,
        whisper_backend=whisper_backend,
        accounts_count=len(processor.file_store.list_accounts()),
        integrations=summary.get("integrations", {}),
        output_dir="outputs/accounts",
        template_dir="templates"
    )


# ============================================================================
# API Endpoints - Dashboard Stats
# ============================================================================

@app.get("/api/dashboard/stats")
async def api_dashboard_stats():
    """Get dashboard statistics."""
    run_stats = calculate_run_stats()
    task_summary = task_tracker.get_summary()
    accounts = processor.file_store.list_accounts()

    success_rate = 0
    if run_stats["total"] > 0:
        success_rate = round(run_stats["successful"] / run_stats["total"] * 100)

    return {
        "accounts_count": len(accounts),
        "total_runs": run_stats["total"],
        "success_rate": success_rate,
        "pending_tasks": task_summary.get("pending", 0)
    }


# ============================================================================
# API Endpoints - Runs
# ============================================================================

@app.get("/api/runs")
async def api_list_runs():
    """List all runs."""
    history = run_tracker.get_history()
    return {"runs": history.get("runs", [])}


@app.get("/api/runs/latest")
async def api_latest_run():
    """Get latest run details."""
    latest = run_tracker.get_latest_summary()
    if not latest:
        raise HTTPException(status_code=404, detail="No runs found")
    return latest


@app.get("/api/runs/{run_id}")
async def api_get_run(run_id: str):
    """Get specific run details."""
    run_file = Path(f"outputs/runs/run_{run_id}.json")
    if not run_file.exists():
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    with open(run_file, 'r') as f:
        return json.load(f)


# ============================================================================
# API Endpoints - Tasks
# ============================================================================

@app.get("/api/tasks")
async def api_list_tasks():
    """List all tasks."""
    return task_tracker.local.tasks


@app.get("/api/tasks/{task_id}")
async def api_get_task(task_id: str):
    """Get specific task."""
    for task in task_tracker.local.tasks.get("tasks", []):
        if task.get("id") == task_id:
            return task
    raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")


@app.post("/api/tasks/{task_id}/complete")
async def api_complete_task(task_id: str):
    """Mark task as completed."""
    result = task_tracker.local.update_task_status(task_id, "completed")
    if not result:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
    return {"status": "completed", "task": result}


@app.post("/api/tasks/export-markdown")
async def api_export_tasks_markdown():
    """Export tasks as markdown."""
    content = task_tracker.local.export_markdown("outputs/TASKS.md")
    return {"status": "exported", "file": "outputs/TASKS.md"}


@app.get("/api/tasks/summary")
async def api_tasks_summary():
    """Get tasks summary with integrations."""
    return task_tracker.get_summary()


# ============================================================================
# API Endpoints - Transcription
# ============================================================================

@app.post("/api/transcribe")
async def api_transcribe(request: TranscribeRequest):
    """Transcribe a single audio file."""
    try:
        from scripts.transcribe_whisper import transcribe_audio, check_whisper_available

        available, backend = check_whisper_available()
        if not available:
            return {"error": "Whisper is not installed"}

        audio_path = Path(request.audio_path)
        if not audio_path.exists():
            return {"error": f"Audio file not found: {request.audio_path}"}

        output_dir = Path(request.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        transcript = transcribe_audio(
            audio_path,
            model_size=request.model_size,
            language=request.language
        )

        output_file = output_dir / f"{audio_path.stem}.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(transcript)

        return {
            "success": True,
            "transcript": transcript,
            "output_file": str(output_file),
            "length": len(transcript)
        }

    except ImportError:
        return {"error": "Whisper module not available"}
    except Exception as e:
        logger.error(f"Transcription error: {e}")
        return {"error": str(e)}


@app.post("/api/transcribe-batch")
async def api_transcribe_batch(request: BatchTranscribeRequest):
    """Batch transcribe audio files."""
    try:
        from scripts.transcribe_whisper import process_batch

        input_path = Path(request.input_dir)
        if not input_path.exists():
            return {"error": f"Input directory not found: {request.input_dir}"}

        output_dir = Path(request.output_dir)
        result = process_batch(
            input_path,
            output_dir,
            model_size=request.model_size,
            language=request.language
        )

        return result

    except ImportError:
        return {"error": "Whisper module not available"}
    except Exception as e:
        logger.error(f"Batch transcription error: {e}")
        return {"error": str(e)}


@app.get("/api/transcription-history")
async def api_transcription_history():
    """Get transcription history."""
    history, summary = get_transcription_history()
    return {
        "history": history,
        "summary": summary
    }


# ============================================================================
# API Endpoints - Accounts (Original)
# ============================================================================

@app.get("/api/accounts")
async def list_accounts():
    """List all processed accounts."""
    accounts = processor.file_store.list_accounts()
    result = []
    for account in accounts:
        versions = processor.file_store.list_versions(account)
        result.append({
            "account_id": account,
            "versions": versions
        })
    return {"accounts": result}


@app.get("/api/accounts/{account_id}")
async def get_account(account_id: str, version: str = "v1"):
    """Get account details."""
    memo = processor.file_store.load_account_memo(account_id, version)
    if not memo:
        raise HTTPException(status_code=404, detail=f"Account not found: {account_id} ({version})")

    spec = processor.file_store.load_agent_spec(account_id, version)
    changelog = processor.file_store.load_changelog(account_id, version) if version != "v1" else None

    return {
        "account_id": account_id,
        "version": version,
        "account_memo": memo,
        "agent_spec": spec,
        "changelog": changelog
    }


@app.post("/api/process-demo")
async def process_demo(request: ProcessDemoRequest):
    """Process a demo transcript (Pipeline A)."""
    try:
        result = processor.process_demo(request.transcript_path, request.account_id)
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing demo: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/process-onboarding")
async def process_onboarding(request: ProcessOnboardingRequest):
    """Process an onboarding transcript (Pipeline B)."""
    try:
        result = processor.process_onboarding(request.transcript_path, request.account_id)
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing onboarding: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/batch-process")
async def batch_process(request: BatchProcessRequest):
    """Process multiple transcripts in batch."""
    try:
        # Track the run
        run_tracker.start_run("batch", config={
            "demo_dir": request.demo_dir,
            "onboarding_dir": request.onboarding_dir,
            "use_llm": request.use_llm
        })

        result = processor.batch_process(
            request.demo_dir,
            request.onboarding_dir,
            request.mapping
        )

        # Update run config with counts
        run_tracker._current_run.config["demo_count"] = result["summary"]["total_demos"]
        run_tracker._current_run.config["onboarding_count"] = result["summary"]["total_onboardings"]

        # Record results
        for item in result.get("processed", []):
            from scripts.observability import AccountResult
            acc_result = AccountResult(
                account_id=item.get("result", {}).get("account_id", "unknown"),
                version=item.get("result", {}).get("version", "v1"),
                status="success"
            )
            run_tracker.record_account(acc_result)

        for item in result.get("errors", []):
            from scripts.observability import AccountResult
            acc_result = AccountResult(
                account_id=item.get("file", "unknown"),
                version="v1",
                status="failed",
                errors=[item.get("error", "Unknown error")]
            )
            run_tracker.record_account(acc_result)

        run_tracker.finish_run()

        return result
    except Exception as e:
        logger.error(f"Error in batch processing: {e}")
        if run_tracker._current_run:
            run_tracker.add_error(str(e))
            run_tracker.finish_run()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/accounts/{account_id}/diff")
async def get_diff(account_id: str):
    """Get the diff/changelog between v1 and v2."""
    changelog = processor.file_store.load_changelog(account_id, "v2")
    if not changelog:
        raise HTTPException(status_code=404, detail="No v2 changelog found")

    return {
        "account_id": account_id,
        "changelog": changelog
    }


@app.delete("/api/accounts/{account_id}")
async def delete_account(account_id: str):
    """Delete an account and all its versions."""
    success = processor.file_store.delete_account(account_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Account not found: {account_id}")
    return {"status": "deleted", "account_id": account_id}


@app.get("/api/health")
async def health_check():
    """Detailed health check."""
    whisper_available, whisper_backend = get_whisper_status()
    return {
        "status": "healthy",
        "llm_enabled": processor.llm_enabled,
        "llm_available": processor.extractor.llm_extractor.is_available,
        "whisper_available": whisper_available,
        "whisper_backend": whisper_backend,
        "accounts_count": len(processor.file_store.list_accounts()),
        "integrations": task_tracker.get_summary().get("integrations", {})
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
