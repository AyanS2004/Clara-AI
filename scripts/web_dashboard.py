#!/usr/bin/env python3
"""
Clara AI - Internal Operations Dashboard

A full-featured web UI for managing the Clara AI automation pipeline.
- Process demo and onboarding transcripts
- View and manage accounts
- Track tasks and questions
- Monitor system health

Run with: python scripts/web_dashboard.py
"""

import json
import logging
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime

try:
    from fastapi import FastAPI, HTTPException, Request, Form, UploadFile, File
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
    from fastapi.templating import Jinja2Templates
    from pydantic import BaseModel
except ImportError:
    print("Error: FastAPI required. Install with: pip install fastapi uvicorn python-multipart jinja2")
    raise

try:
    import httpx
except ImportError:
    httpx = None

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.storage.file_store import FileStore
from scripts.diff.changelog import compare_memos
from scripts.main import ClaraProcessor
from scripts.task_tracker import get_tracker
from scripts.transcribe_whisper import (
    process_batch as whisper_process_batch,
    check_whisper_available,
    AUDIO_EXTENSIONS as WHISPER_AUDIO_EXTENSIONS,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("clara-dashboard")

# Initialize FastAPI app
app = FastAPI(
    title="Clara AI Operations",
    description="Internal operations dashboard for Clara AI",
    version="2.0.0"
)

# Initialize components
file_store = FileStore(base_dir="outputs/accounts")
processor = ClaraProcessor(
    output_dir="outputs/accounts",
    template_dir="templates",
    llm_enabled=True
)
task_tracker = get_tracker()

# Set up Jinja2 templates for the modern dashboard
templates_dir = Path(__file__).parent.parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))

# Mount static files directory
static_dir = Path(__file__).parent.parent / "static"
static_dir.mkdir(exist_ok=True)
(static_dir / "js").mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Workflows directory for visual workflow builder
workflows_dir = Path(__file__).parent.parent / "workflows"
workflows_dir.mkdir(exist_ok=True)

# Ensure data directories exist
Path("data/transcripts/demo").mkdir(parents=True, exist_ok=True)
Path("data/transcripts/onboarding").mkdir(parents=True, exist_ok=True)


def get_base_styles():
    """Return CSS variables and base styles."""
    return """
    :root {
        --primary: #4f46e5;
        --primary-hover: #4338ca;
        --primary-light: #e0e7ff;
        --success: #059669;
        --success-light: #d1fae5;
        --warning: #d97706;
        --warning-light: #fef3c7;
        --danger: #dc2626;
        --danger-light: #fee2e2;
        --gray-50: #f9fafb;
        --gray-100: #f3f4f6;
        --gray-200: #e5e7eb;
        --gray-300: #d1d5db;
        --gray-400: #9ca3af;
        --gray-500: #6b7280;
        --gray-600: #4b5563;
        --gray-700: #374151;
        --gray-800: #1f2937;
        --gray-900: #111827;
        --sidebar-width: 260px;
        --header-height: 64px;
    }

    * {
        box-sizing: border-box;
        margin: 0;
        padding: 0;
    }

    body {
        font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
        background: var(--gray-100);
        color: var(--gray-800);
        line-height: 1.5;
        min-height: 100vh;
    }

    /* Layout */
    .app-container {
        display: flex;
        min-height: 100vh;
    }

    /* Sidebar */
    .sidebar {
        width: var(--sidebar-width);
        background: var(--gray-900);
        color: white;
        position: fixed;
        top: 0;
        left: 0;
        height: 100vh;
        overflow-y: auto;
        z-index: 100;
    }

    .sidebar-header {
        padding: 1.25rem 1.5rem;
        border-bottom: 1px solid var(--gray-700);
        display: flex;
        align-items: center;
        gap: 0.75rem;
    }

    .sidebar-logo {
        width: 36px;
        height: 36px;
        background: var(--primary);
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 1.125rem;
    }

    .sidebar-title {
        font-size: 1.125rem;
        font-weight: 600;
    }

    .sidebar-subtitle {
        font-size: 0.75rem;
        color: var(--gray-400);
    }

    .sidebar-nav {
        padding: 1rem 0;
    }

    .nav-section {
        padding: 0.5rem 1rem;
        margin-top: 0.5rem;
    }

    .nav-section-title {
        font-size: 0.6875rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--gray-500);
        padding: 0 0.5rem;
        margin-bottom: 0.5rem;
    }

    .nav-link {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        padding: 0.625rem 0.75rem;
        color: var(--gray-300);
        text-decoration: none;
        border-radius: 6px;
        font-size: 0.875rem;
        transition: all 0.15s ease;
        margin-bottom: 2px;
    }

    .nav-link:hover {
        background: var(--gray-800);
        color: white;
    }

    .nav-link.active {
        background: var(--primary);
        color: white;
    }

    .nav-link svg {
        width: 18px;
        height: 18px;
        opacity: 0.7;
    }

    .nav-link.active svg {
        opacity: 1;
    }

    .nav-badge {
        margin-left: auto;
        background: var(--gray-700);
        color: var(--gray-300);
        padding: 0.125rem 0.5rem;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 500;
    }

    .nav-link.active .nav-badge {
        background: rgba(255,255,255,0.2);
        color: white;
    }

    /* Main Content */
    .main-content {
        flex: 1;
        margin-left: var(--sidebar-width);
        min-height: 100vh;
    }

    .main-header {
        background: white;
        border-bottom: 1px solid var(--gray-200);
        padding: 0 2rem;
        height: var(--header-height);
        display: flex;
        align-items: center;
        justify-content: space-between;
        position: sticky;
        top: 0;
        z-index: 50;
    }

    .page-title {
        font-size: 1.25rem;
        font-weight: 600;
        color: var(--gray-900);
    }

    .header-actions {
        display: flex;
        align-items: center;
        gap: 1rem;
    }

    .main-body {
        padding: 2rem;
    }

    /* Cards */
    .card {
        background: white;
        border-radius: 8px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        border: 1px solid var(--gray-200);
        margin-bottom: 1.5rem;
    }

    .card-header {
        padding: 1rem 1.25rem;
        border-bottom: 1px solid var(--gray-200);
        display: flex;
        align-items: center;
        justify-content: space-between;
    }

    .card-title {
        font-size: 1rem;
        font-weight: 600;
        color: var(--gray-900);
    }

    .card-body {
        padding: 1.25rem;
    }

    .card-footer {
        padding: 1rem 1.25rem;
        border-top: 1px solid var(--gray-200);
        background: var(--gray-50);
        border-radius: 0 0 8px 8px;
    }

    /* Stats Grid */
    .stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 1rem;
        margin-bottom: 1.5rem;
    }

    .stat-card {
        background: white;
        padding: 1.25rem;
        border-radius: 8px;
        border: 1px solid var(--gray-200);
    }

    .stat-label {
        font-size: 0.75rem;
        font-weight: 500;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--gray-500);
        margin-bottom: 0.5rem;
    }

    .stat-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: var(--gray-900);
    }

    .stat-change {
        font-size: 0.75rem;
        margin-top: 0.25rem;
    }

    .stat-change.positive { color: var(--success); }
    .stat-change.negative { color: var(--danger); }

    /* Tables */
    .table-container {
        overflow-x: auto;
    }

    table {
        width: 100%;
        border-collapse: collapse;
    }

    th, td {
        text-align: left;
        padding: 0.875rem 1rem;
        border-bottom: 1px solid var(--gray-200);
    }

    th {
        background: var(--gray-50);
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: var(--gray-600);
    }

    tr:hover {
        background: var(--gray-50);
    }

    /* Badges */
    .badge {
        display: inline-flex;
        align-items: center;
        padding: 0.25rem 0.625rem;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 500;
    }

    .badge-success {
        background: var(--success-light);
        color: var(--success);
    }

    .badge-warning {
        background: var(--warning-light);
        color: var(--warning);
    }

    .badge-primary {
        background: var(--primary-light);
        color: var(--primary);
    }

    .badge-danger {
        background: var(--danger-light);
        color: var(--danger);
    }

    .badge-gray {
        background: var(--gray-200);
        color: var(--gray-600);
    }

    /* Buttons */
    .btn {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 0.5rem;
        padding: 0.5rem 1rem;
        border-radius: 6px;
        font-size: 0.875rem;
        font-weight: 500;
        text-decoration: none;
        cursor: pointer;
        transition: all 0.15s ease;
        border: none;
        outline: none;
    }

    .btn:disabled {
        opacity: 0.5;
        cursor: not-allowed;
    }

    .btn-primary {
        background: var(--primary);
        color: white;
    }

    .btn-primary:hover:not(:disabled) {
        background: var(--primary-hover);
    }

    .btn-success {
        background: var(--success);
        color: white;
    }

    .btn-success:hover:not(:disabled) {
        background: #047857;
    }

    .btn-danger {
        background: var(--danger);
        color: white;
    }

    .btn-danger:hover:not(:disabled) {
        background: #b91c1c;
    }

    .btn-outline {
        background: white;
        border: 1px solid var(--gray-300);
        color: var(--gray-700);
    }

    .btn-outline:hover:not(:disabled) {
        background: var(--gray-50);
        border-color: var(--gray-400);
    }

    .btn-sm {
        padding: 0.375rem 0.75rem;
        font-size: 0.8125rem;
    }

    .btn-lg {
        padding: 0.75rem 1.5rem;
        font-size: 1rem;
    }

    /* Forms */
    .form-group {
        margin-bottom: 1.25rem;
    }

    .form-label {
        display: block;
        font-size: 0.875rem;
        font-weight: 500;
        color: var(--gray-700);
        margin-bottom: 0.375rem;
    }

    .form-input, .form-select, .form-textarea {
        width: 100%;
        padding: 0.625rem 0.875rem;
        border: 1px solid var(--gray-300);
        border-radius: 6px;
        font-size: 0.875rem;
        transition: all 0.15s ease;
        background: white;
    }

    .form-input:focus, .form-select:focus, .form-textarea:focus {
        outline: none;
        border-color: var(--primary);
        box-shadow: 0 0 0 3px var(--primary-light);
    }

    .form-textarea {
        min-height: 200px;
        resize: vertical;
        font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
    }

    .form-help {
        font-size: 0.8125rem;
        color: var(--gray-500);
        margin-top: 0.375rem;
    }

    .form-error {
        font-size: 0.8125rem;
        color: var(--danger);
        margin-top: 0.375rem;
    }

    /* File Upload */
    .file-upload {
        border: 2px dashed var(--gray-300);
        border-radius: 8px;
        padding: 2rem;
        text-align: center;
        cursor: pointer;
        transition: all 0.15s ease;
        background: var(--gray-50);
    }

    .file-upload:hover {
        border-color: var(--primary);
        background: var(--primary-light);
    }

    .file-upload.drag-over {
        border-color: var(--primary);
        background: var(--primary-light);
    }

    .file-upload-icon {
        width: 48px;
        height: 48px;
        margin: 0 auto 1rem;
        color: var(--gray-400);
    }

    .file-upload-text {
        font-size: 0.875rem;
        color: var(--gray-600);
    }

    .file-upload-text strong {
        color: var(--primary);
    }

    /* JSON Viewer */
    .json-viewer {
        background: var(--gray-900);
        color: #e5e7eb;
        padding: 1rem;
        border-radius: 6px;
        overflow-x: auto;
        font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
        font-size: 0.8125rem;
        line-height: 1.6;
        max-height: 500px;
        overflow-y: auto;
    }

    .json-key { color: #93c5fd; }
    .json-string { color: #86efac; }
    .json-number { color: #fde047; }
    .json-boolean, .json-null { color: #f472b6; }

    /* Diff Viewer */
    .diff-item {
        padding: 1rem;
        background: var(--gray-50);
        border-radius: 6px;
        margin-bottom: 0.75rem;
        border-left: 4px solid var(--primary);
    }

    .diff-field {
        font-weight: 600;
        color: var(--gray-900);
        margin-bottom: 0.5rem;
    }

    .diff-type {
        font-size: 0.75rem;
        text-transform: uppercase;
        color: var(--gray-500);
        margin-left: 0.5rem;
    }

    .diff-old {
        background: var(--danger-light);
        color: var(--danger);
        padding: 0.25rem 0.5rem;
        border-radius: 4px;
        font-size: 0.8125rem;
        text-decoration: line-through;
        margin-bottom: 0.25rem;
        display: inline-block;
    }

    .diff-new {
        background: var(--success-light);
        color: var(--success);
        padding: 0.25rem 0.5rem;
        border-radius: 4px;
        font-size: 0.8125rem;
        display: inline-block;
    }

    /* Tabs */
    .tabs {
        display: flex;
        border-bottom: 1px solid var(--gray-200);
        margin-bottom: 1.5rem;
    }

    .tab {
        padding: 0.75rem 1.25rem;
        font-size: 0.875rem;
        font-weight: 500;
        color: var(--gray-600);
        text-decoration: none;
        border-bottom: 2px solid transparent;
        margin-bottom: -1px;
        transition: all 0.15s ease;
        cursor: pointer;
        background: none;
        border-top: none;
        border-left: none;
        border-right: none;
    }

    .tab:hover {
        color: var(--gray-900);
    }

    .tab.active {
        color: var(--primary);
        border-bottom-color: var(--primary);
    }

    /* Toast Notifications */
    .toast-container {
        position: fixed;
        top: 1rem;
        right: 1rem;
        z-index: 1000;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
    }

    .toast {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        padding: 1rem 1.25rem;
        background: white;
        border-radius: 8px;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
        border: 1px solid var(--gray-200);
        animation: slideIn 0.3s ease;
        max-width: 400px;
    }

    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }

    .toast.success { border-left: 4px solid var(--success); }
    .toast.error { border-left: 4px solid var(--danger); }
    .toast.warning { border-left: 4px solid var(--warning); }
    .toast.info { border-left: 4px solid var(--primary); }

    .toast-message {
        flex: 1;
        font-size: 0.875rem;
        color: var(--gray-800);
    }

    .toast-close {
        background: none;
        border: none;
        color: var(--gray-400);
        cursor: pointer;
        padding: 0.25rem;
    }

    /* Modal */
    .modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(0, 0, 0, 0.5);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1000;
        opacity: 0;
        visibility: hidden;
        transition: all 0.2s ease;
    }

    .modal-overlay.active {
        opacity: 1;
        visibility: visible;
    }

    .modal {
        background: white;
        border-radius: 12px;
        width: 100%;
        max-width: 500px;
        max-height: 90vh;
        overflow-y: auto;
        transform: scale(0.95);
        transition: transform 0.2s ease;
    }

    .modal-overlay.active .modal {
        transform: scale(1);
    }

    .modal-header {
        padding: 1.25rem 1.5rem;
        border-bottom: 1px solid var(--gray-200);
        display: flex;
        align-items: center;
        justify-content: space-between;
    }

    .modal-title {
        font-size: 1.125rem;
        font-weight: 600;
        color: var(--gray-900);
    }

    .modal-close {
        background: none;
        border: none;
        color: var(--gray-400);
        cursor: pointer;
        padding: 0.25rem;
    }

    .modal-body {
        padding: 1.5rem;
    }

    .modal-footer {
        padding: 1rem 1.5rem;
        border-top: 1px solid var(--gray-200);
        display: flex;
        justify-content: flex-end;
        gap: 0.75rem;
    }

    /* Loading Spinner */
    .spinner {
        width: 20px;
        height: 20px;
        border: 2px solid currentColor;
        border-right-color: transparent;
        border-radius: 50%;
        animation: spin 0.75s linear infinite;
    }

    @keyframes spin {
        to { transform: rotate(360deg); }
    }

    .loading-overlay {
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(255, 255, 255, 0.8);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 10;
    }

    /* Empty State */
    .empty-state {
        text-align: center;
        padding: 3rem 2rem;
        color: var(--gray-500);
    }

    .empty-state-icon {
        width: 64px;
        height: 64px;
        margin: 0 auto 1rem;
        color: var(--gray-300);
    }

    .empty-state h3 {
        font-size: 1.125rem;
        font-weight: 600;
        color: var(--gray-700);
        margin-bottom: 0.5rem;
    }

    .empty-state p {
        font-size: 0.875rem;
        max-width: 300px;
        margin: 0 auto;
    }

    /* Breadcrumb */
    .breadcrumb {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-size: 0.875rem;
        color: var(--gray-500);
        margin-bottom: 1rem;
    }

    .breadcrumb a {
        color: var(--gray-600);
        text-decoration: none;
    }

    .breadcrumb a:hover {
        color: var(--primary);
    }

    .breadcrumb-separator {
        color: var(--gray-400);
    }

    /* Task List */
    .task-item {
        display: flex;
        align-items: flex-start;
        gap: 1rem;
        padding: 1rem;
        border-bottom: 1px solid var(--gray-200);
    }

    .task-item:last-child {
        border-bottom: none;
    }

    .task-checkbox {
        margin-top: 0.125rem;
    }

    .task-content {
        flex: 1;
    }

    .task-title {
        font-weight: 500;
        color: var(--gray-900);
        margin-bottom: 0.25rem;
    }

    .task-meta {
        font-size: 0.8125rem;
        color: var(--gray-500);
    }

    .task-actions {
        display: flex;
        gap: 0.5rem;
    }

    /* Health Indicators */
    .health-indicator {
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    .health-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
    }

    .health-dot.healthy { background: var(--success); }
    .health-dot.warning { background: var(--warning); }
    .health-dot.error { background: var(--danger); }

    /* Utility */
    .text-muted { color: var(--gray-500); }
    .text-sm { font-size: 0.875rem; }
    .text-xs { font-size: 0.75rem; }
    .mt-1 { margin-top: 0.25rem; }
    .mt-2 { margin-top: 0.5rem; }
    .mt-4 { margin-top: 1rem; }
    .mb-2 { margin-bottom: 0.5rem; }
    .mb-4 { margin-bottom: 1rem; }
    .flex { display: flex; }
    .items-center { align-items: center; }
    .justify-between { justify-content: space-between; }
    .gap-2 { gap: 0.5rem; }
    .gap-4 { gap: 1rem; }
    """


def get_icons():
    """Return SVG icons."""
    return {
        "dashboard": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>',
        "accounts": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
        "process": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="16 16 12 12 8 16"/><line x1="12" y1="12" x2="12" y2="21"/><path d="M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3"/></svg>',
        "audio": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>',
        "workflows": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="6" cy="6" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/><path d="M8 6h8M6 8v8M18 8v8M8 18h8"/></svg>',
        "tasks": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
        "settings": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M12 1v6m0 6v10M4.22 4.22l4.24 4.24m7.08 7.08l4.24 4.24M1 12h6m6 0h10M4.22 19.78l4.24-4.24m7.08-7.08l4.24-4.24"/></svg>',
        "upload": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>',
        "check": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>',
        "x": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
        "trash": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
        "eye": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>',
        "refresh": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>',
        "file": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><polyline points="13 2 13 9 20 9"/></svg>',
    }


def get_javascript():
    """Return JavaScript for interactivity."""
    return """
    // Toast notifications
    function showToast(message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <span class="toast-message">${message}</span>
            <button class="toast-close" onclick="this.parentElement.remove()">&times;</button>
        `;
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 5000);
    }

    // Modal handling
    function openModal(modalId) {
        document.getElementById(modalId).classList.add('active');
    }

    function closeModal(modalId) {
        document.getElementById(modalId).classList.remove('active');
    }

    // Close modal on overlay click
    document.querySelectorAll('.modal-overlay').forEach(overlay => {
        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) {
                overlay.classList.remove('active');
            }
        });
    });

    // Process Demo Form
    async function processDemo(event) {
        event.preventDefault();
        const form = event.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const originalText = submitBtn.innerHTML;

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner"></span> Processing...';

        const transcript = document.getElementById('demo-transcript').value;
        const accountId = document.getElementById('demo-account-id').value || null;

        try {
            // First, save the transcript to a temp file
            const saveResponse = await fetch('/api/save-transcript', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    content: transcript,
                    type: 'demo',
                    account_id: accountId
                })
            });

            if (!saveResponse.ok) throw new Error('Failed to save transcript');
            const { file_path } = await saveResponse.json();

            // Then process it
            const response = await fetch('/api/process-demo', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    transcript_path: file_path,
                    account_id: accountId
                })
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Processing failed');
            }

            const result = await response.json();
            showToast(`Successfully processed demo for ${result.account_id}`, 'success');
            form.reset();

            // Redirect to account page
            setTimeout(() => {
                window.location.href = `/account/${result.account_id}?version=v1`;
            }, 1500);

        } catch (error) {
            showToast(`Error: ${error.message}`, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // Process Onboarding Form
    async function processOnboarding(event) {
        event.preventDefault();
        const form = event.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const originalText = submitBtn.innerHTML;

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner"></span> Processing...';

        const transcript = document.getElementById('onboarding-transcript').value;
        const accountId = document.getElementById('onboarding-account-id').value;

        if (!accountId) {
            showToast('Please select an account', 'error');
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
            return;
        }

        try {
            // Save transcript
            const saveResponse = await fetch('/api/save-transcript', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    content: transcript,
                    type: 'onboarding',
                    account_id: accountId
                })
            });

            if (!saveResponse.ok) throw new Error('Failed to save transcript');
            const { file_path } = await saveResponse.json();

            // Process it
            const response = await fetch('/api/process-onboarding', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    transcript_path: file_path,
                    account_id: accountId
                })
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Processing failed');
            }

            const result = await response.json();
            showToast(`Successfully processed onboarding for ${accountId}`, 'success');
            form.reset();

            // Redirect to diff page
            setTimeout(() => {
                window.location.href = `/account/${accountId}/diff`;
            }, 1500);

        } catch (error) {
            showToast(`Error: ${error.message}`, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // Run n8n Demo Workflow
    async function runN8nDemo(event) {
        event.preventDefault();
        const form = event.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const originalText = submitBtn.innerHTML;

        const transcriptPath = document.getElementById('n8n-demo-path').value.trim();
        const accountId = document.getElementById('n8n-demo-account').value.trim();

        if (!transcriptPath || !accountId) {
            showToast('Please provide both transcript path and account ID.', 'warning');
            return;
        }

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner"></span> Running...';

        try {
            const res = await fetch('/api/n8n/demo', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ transcript_path: transcriptPath, account_id: accountId })
            });

            const data = await res.json();
            if (!res.ok || !data.success) {
                throw new Error(data.detail || data.error || 'Failed to run n8n demo workflow');
            }

            showToast(`n8n demo workflow triggered for ${accountId}`, 'success');
        } catch (error) {
            console.error(error);
            showToast(error.message || 'Failed to run n8n demo workflow', 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // Run n8n Onboarding Workflow
    async function runN8nOnboarding(event) {
        event.preventDefault();
        const form = event.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const originalText = submitBtn.innerHTML;

        const transcriptPath = document.getElementById('n8n-onboard-path').value.trim();
        const accountId = document.getElementById('n8n-onboard-account').value.trim();

        if (!transcriptPath || !accountId) {
            showToast('Please provide both transcript path and account ID.', 'warning');
            return;
        }

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner"></span> Running...';

        try {
            const res = await fetch('/api/n8n/onboarding', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ transcript_path: transcriptPath, account_id: accountId })
            });

            const data = await res.json();
            if (!res.ok || !data.success) {
                throw new Error(data.detail || data.error || 'Failed to run n8n onboarding workflow');
            }

            showToast(`n8n onboarding workflow triggered for ${accountId}`, 'success');
        } catch (error) {
            console.error(error);
            showToast(error.message || 'Failed to run n8n onboarding workflow', 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // Transcribe Audio (Whisper)
    async function transcribeAudio(event) {
        event.preventDefault();
        const form = event.target;
        const submitBtn = form.querySelector('button[type="submit"]');
        const originalText = submitBtn.innerHTML;

        const fileInput = form.querySelector('input[name="audio"]');
        if (!fileInput.files || fileInput.files.length === 0) {
            showToast('Please select an audio file.', 'warning');
            return;
        }

        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="spinner"></span> Transcribing...';

        const formData = new FormData(form);

        try {
            const response = await fetch('/api/transcribe-audio', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const error = await response.json().catch(() => ({}));
                throw new Error(error.detail || 'Transcription failed');
            }

            const result = await response.json();
            showToast('Transcription complete. Transcript saved to ' + result.output, 'success');

            const resultEl = document.getElementById('audio-result');
            if (resultEl) {
                resultEl.textContent = JSON.stringify(result, null, 2);
            }
        } catch (error) {
            console.error(error);
            showToast(error.message || 'Failed to transcribe audio', 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = originalText;
        }
    }

    // Delete account
    async function deleteAccount(accountId) {
        if (!confirm(`Are you sure you want to delete account "${accountId}"? This cannot be undone.`)) {
            return;
        }

        try {
            const response = await fetch(`/api/accounts/${accountId}`, {
                method: 'DELETE'
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Delete failed');
            }

            showToast(`Account "${accountId}" deleted successfully`, 'success');
            setTimeout(() => window.location.href = '/', 1500);

        } catch (error) {
            showToast(`Error: ${error.message}`, 'error');
        }
    }

    // Update task status
    async function updateTaskStatus(taskId, status) {
        try {
            const response = await fetch(`/api/tasks/${taskId}/status`, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status })
            });

            if (!response.ok) throw new Error('Failed to update task');

            showToast('Task updated', 'success');
            location.reload();

        } catch (error) {
            showToast(`Error: ${error.message}`, 'error');
        }
    }

    // Tab switching
    function showTab(tabName) {
        document.querySelectorAll('[data-tab-content]').forEach(el => {
            el.style.display = el.dataset.tabContent === tabName ? 'block' : 'none';
        });
        document.querySelectorAll('.tab').forEach(el => {
            el.classList.toggle('active', el.dataset.tab === tabName);
        });
    }

    // File drop zone
    document.querySelectorAll('.file-upload').forEach(zone => {
        const textarea = zone.parentElement.querySelector('textarea');

        zone.addEventListener('dragover', (e) => {
            e.preventDefault();
            zone.classList.add('drag-over');
        });

        zone.addEventListener('dragleave', () => {
            zone.classList.remove('drag-over');
        });

        zone.addEventListener('drop', async (e) => {
            e.preventDefault();
            zone.classList.remove('drag-over');

            const file = e.dataTransfer.files[0];
            if (file && file.type === 'text/plain') {
                const text = await file.text();
                textarea.value = text;
                showToast(`Loaded: ${file.name}`, 'success');
            } else {
                showToast('Please drop a .txt file', 'error');
            }
        });

        zone.addEventListener('click', () => {
            const input = document.createElement('input');
            input.type = 'file';
            input.accept = '.txt';
            input.onchange = async (e) => {
                const file = e.target.files[0];
                if (file) {
                    const text = await file.text();
                    textarea.value = text;
                    showToast(`Loaded: ${file.name}`, 'success');
                }
            };
            input.click();
        });
    });

    // Refresh health status
    async function refreshHealth() {
        try {
            const response = await fetch('/api/health');
            const data = await response.json();

            document.querySelectorAll('[data-health]').forEach(el => {
                const key = el.dataset.health;
                if (data[key] !== undefined) {
                    el.textContent = data[key] ? 'Available' : 'Unavailable';
                    el.className = data[key] ? 'badge badge-success' : 'badge badge-gray';
                }
            });

            showToast('Health status refreshed', 'info');
        } catch (error) {
            showToast('Failed to refresh health status', 'error');
        }
    }
    """


def format_json_html(data, indent=0):
    """Format JSON data as syntax-highlighted HTML."""
    if isinstance(data, dict):
        if not data:
            return '<span class="json-null">{}</span>'
        lines = ['{']
        items = list(data.items())
        for i, (key, value) in enumerate(items):
            comma = ',' if i < len(items) - 1 else ''
            formatted_value = format_json_html(value, indent + 1)
            lines.append(f'{"  " * (indent + 1)}<span class="json-key">"{key}"</span>: {formatted_value}{comma}')
        lines.append(f'{"  " * indent}}}')
        return '\n'.join(lines)
    elif isinstance(data, list):
        if not data:
            return '<span class="json-null">[]</span>'
        lines = ['[']
        for i, item in enumerate(data):
            comma = ',' if i < len(data) - 1 else ''
            formatted_item = format_json_html(item, indent + 1)
            lines.append(f'{"  " * (indent + 1)}{formatted_item}{comma}')
        lines.append(f'{"  " * indent}]')
        return '\n'.join(lines)
    elif isinstance(data, str):
        escaped = data.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        # Truncate very long strings
        if len(escaped) > 500:
            escaped = escaped[:500] + '...'
        return f'<span class="json-string">"{escaped}"</span>'
    elif isinstance(data, bool):
        return f'<span class="json-boolean">{str(data).lower()}</span>'
    elif data is None:
        return '<span class="json-null">null</span>'
    elif isinstance(data, (int, float)):
        return f'<span class="json-number">{data}</span>'
    else:
        return f'<span class="json-string">"{str(data)}"</span>'


def generate_sidebar(active_page: str, stats: dict):
    """Generate the sidebar HTML."""
    icons = get_icons()

    nav_items = [
        ("dashboard", "Dashboard", "/", icons["dashboard"], None),
        ("accounts", "Accounts", "/accounts", icons["accounts"], stats.get("total_accounts", 0)),
        ("audio", "Audio → Transcript", "/audio", icons["audio"], None),
        ("process", "Process Transcript", "/process", icons["process"], None),
        ("workflows", "Workflows (n8n)", "/workflows", icons["workflows"], None),
        ("tasks", "Tasks", "/tasks", icons["tasks"], stats.get("pending_tasks", 0)),
        ("settings", "Settings", "/settings", icons["settings"], None),
    ]

    nav_html = ""
    for page_id, label, href, icon, badge in nav_items:
        active = "active" if active_page == page_id else ""
        badge_html = f'<span class="nav-badge">{badge}</span>' if badge else ""
        nav_html += f'''
        <a href="{href}" class="nav-link {active}">
            {icon}
            <span>{label}</span>
            {badge_html}
        </a>
        '''

    return f'''
    <aside class="sidebar">
        <div class="sidebar-header">
            <div class="sidebar-logo">C</div>
            <div>
                <div class="sidebar-title">Clara AI</div>
                <div class="sidebar-subtitle">Operations</div>
            </div>
        </div>
        <nav class="sidebar-nav">
            <div class="nav-section">
                <div class="nav-section-title">Main</div>
                {nav_html}
            </div>
        </nav>
    </aside>
    '''


def generate_page(title: str, content: str, active_page: str, stats: dict = None):
    """Generate a complete page with sidebar and content."""
    if stats is None:
        stats = {
            "total_accounts": len(file_store.list_accounts()),
            "pending_tasks": len(task_tracker.local.get_pending_tasks())
        }

    return f'''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title} - Clara AI</title>
        <style>{get_base_styles()}</style>
    </head>
    <body>
        <div id="toast-container" class="toast-container"></div>

        <div class="app-container">
            {generate_sidebar(active_page, stats)}

            <main class="main-content">
                {content}
            </main>
        </div>

        <script>{get_javascript()}</script>
    </body>
    </html>
    '''


# ==================== ROUTES ====================

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    """Main dashboard page."""
    accounts = file_store.list_accounts()
    tasks = task_tracker.local.tasks.get("tasks", [])

    # Calculate stats
    total_accounts = len(accounts)
    v2_complete = 0
    v1_only = 0

    for account_id in accounts:
        versions = file_store.list_versions(account_id)
        if "v2" in versions:
            v2_complete += 1
        elif "v1" in versions:
            v1_only += 1

    pending_tasks = len([t for t in tasks if t.get("status") == "pending"])
    completed_tasks = len([t for t in tasks if t.get("status") == "completed"])

    # Recent accounts
    recent_accounts_html = ""
    for account_id in accounts[:5]:
        versions = file_store.list_versions(account_id)
        has_v2 = "v2" in versions
        memo = file_store.load_account_memo(account_id, "v2" if has_v2 else "v1")
        company_name = memo.get("company_name", account_id) if memo else account_id

        badge = '<span class="badge badge-success">V2</span>' if has_v2 else '<span class="badge badge-warning">V1</span>'
        recent_accounts_html += f'''
        <tr>
            <td><a href="/account/{account_id}" style="text-decoration:none;color:var(--gray-900);font-weight:500;">{company_name}</a></td>
            <td>{badge}</td>
            <td><a href="/account/{account_id}" class="btn btn-sm btn-outline">View</a></td>
        </tr>
        '''

    if not recent_accounts_html:
        recent_accounts_html = '''
        <tr>
            <td colspan="3">
                <div class="empty-state">
                    <p>No accounts yet. <a href="/process">Process your first transcript</a></p>
                </div>
            </td>
        </tr>
        '''

    # Recent tasks
    recent_tasks_html = ""
    pending = [t for t in tasks if t.get("status") == "pending"][:5]
    for task in pending:
        recent_tasks_html += f'''
        <div class="task-item">
            <input type="checkbox" class="task-checkbox" onchange="updateTaskStatus('{task["id"]}', 'completed')">
            <div class="task-content">
                <div class="task-title">{task["title"]}</div>
                <div class="task-meta">{task["account_id"]} &middot; {task["version"]}</div>
            </div>
        </div>
        '''

    if not recent_tasks_html:
        recent_tasks_html = '<div class="empty-state"><p>No pending tasks</p></div>'

    content = f'''
    <header class="main-header">
        <h1 class="page-title">Dashboard</h1>
        <div class="header-actions">
            <a href="/process" class="btn btn-primary">
                {get_icons()["upload"]} Process Transcript
            </a>
        </div>
    </header>

    <div class="main-body">
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-label">Total Accounts</div>
                <div class="stat-value">{total_accounts}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">V2 Complete</div>
                <div class="stat-value">{v2_complete}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">V1 Only</div>
                <div class="stat-value">{v1_only}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Pending Tasks</div>
                <div class="stat-value">{pending_tasks}</div>
            </div>
        </div>

        <div style="display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Recent Accounts</span>
                    <a href="/accounts" class="btn btn-sm btn-outline">View All</a>
                </div>
                <div class="card-body" style="padding:0;">
                    <table>
                        <thead>
                            <tr>
                                <th>Account</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {recent_accounts_html}
                        </tbody>
                    </table>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <span class="card-title">Pending Tasks</span>
                    <a href="/tasks" class="btn btn-sm btn-outline">View All</a>
                </div>
                <div class="card-body" style="padding:0;">
                    {recent_tasks_html}
                </div>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Dashboard", content, "dashboard"))


@app.get("/workflows", response_class=HTMLResponse)
async def workflows_page():
    """Workflows page to trigger n8n orchestration from the UI."""
    content = f'''
    <header class="main-header">
        <h1 class="page-title">Workflows (n8n)</h1>
    </header>

    <div class="main-body">
        <div class="card">
            <div class="card-header">
                <span class="card-title">Overview</span>
            </div>
            <div class="card-body">
                <p class="text-sm text-muted">
                    You can run the Clara demo and onboarding pipelines either directly from this dashboard (the
                    <strong>Process Transcript</strong> page) or via <strong>n8n</strong>, a visual workflow engine.
                    n8n is useful when you want other systems to trigger Clara via webhooks.
                </p>
                <p class="text-sm text-muted">
                    This page lets you trigger the n8n webhooks from the UI so you can keep everything in one place.
                    Make sure the n8n container is running and the workflows are active.
                </p>
                <p class="text-sm text-muted">
                    n8n dashboard: <a href="http://localhost:5678" target="_blank" class="link">http://localhost:5678</a>
                </p>
            </div>
        </div>

        <div class="grid grid-2" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:1.5rem;">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Demo → V1 via n8n</span>
                </div>
                <div class="card-body">
                    <form onsubmit="runN8nDemo(event)">
                        <div class="form-group">
                            <label class="form-label">Transcript Path</label>
                            <input type="text" id="n8n-demo-path" class="form-input" placeholder="data/transcripts/demo/sample_demo.txt" required>
                            <p class="form-help">Path is relative to the Clara project root (as seen by the API server).</p>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Account ID</label>
                            <input type="text" id="n8n-demo-account" class="form-input" placeholder="sample_demo" required>
                        </div>
                        <button type="submit" class="btn btn-primary btn-lg">
                            {get_icons()["workflows"]} Run Demo Workflow
                        </button>
                    </form>
                    <p class="form-help mt-2">
                        Calls n8n webhook <code>/webhook/clara-demo-webhook</code> which in turn calls the Clara API at
                        <code>/api/process-demo</code>.
                    </p>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <span class="card-title">Onboarding → V2 via n8n</span>
                </div>
                <div class="card-body">
                    <form onsubmit="runN8nOnboarding(event)">
                        <div class="form-group">
                            <label class="form-label">Transcript Path</label>
                            <input type="text" id="n8n-onboard-path" class="form-input" placeholder="data/transcripts/onboarding/sample_onboarding.txt" required>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Account ID</label>
                            <input type="text" id="n8n-onboard-account" class="form-input" placeholder="sample_demo" required>
                            <p class="form-help">Must match an existing V1 account ID.</p>
                        </div>
                        <button type="submit" class="btn btn-success btn-lg">
                            {get_icons()["workflows"]} Run Onboarding Workflow
                        </button>
                    </form>
                    <p class="form-help mt-2">
                        Calls n8n webhook <code>/webhook/clara-onboarding-webhook</code> which in turn calls the Clara API at
                        <code>/api/process-onboarding</code>.
                    </p>
                </div>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Workflows", content, "workflows"))


@app.get("/accounts", response_class=HTMLResponse)
async def accounts_list():
    """List all accounts."""
    accounts = file_store.list_accounts()

    rows_html = ""
    for account_id in accounts:
        versions = file_store.list_versions(account_id)
        has_v1 = "v1" in versions
        has_v2 = "v2" in versions

        memo = file_store.load_account_memo(account_id, "v2" if has_v2 else "v1")
        company_name = memo.get("company_name", account_id) if memo else account_id
        services = ", ".join(memo.get("services_supported", [])[:3]) if memo else "N/A"
        questions = len(memo.get("questions_or_unknowns", [])) if memo else 0

        if has_v2:
            status_badge = '<span class="badge badge-success">V2 Complete</span>'
        elif has_v1:
            status_badge = '<span class="badge badge-warning">V1 Only</span>'
        else:
            status_badge = '<span class="badge badge-gray">Pending</span>'

        questions_badge = f'<span class="badge badge-warning">{questions} questions</span>' if questions > 0 else ''

        actions = f'''
            <a href="/account/{account_id}" class="btn btn-sm btn-outline">View</a>
            {"<a href='/account/" + account_id + "/diff' class='btn btn-sm btn-primary'>Diff</a>" if has_v2 else ""}
            <button onclick="deleteAccount('{account_id}')" class="btn btn-sm btn-outline" style="color:var(--danger);">Delete</button>
        '''

        rows_html += f'''
        <tr>
            <td>
                <div style="font-weight:500;">{company_name}</div>
                <div class="text-sm text-muted">{account_id}</div>
            </td>
            <td>{services or "Not specified"}</td>
            <td>{status_badge} {questions_badge}</td>
            <td>
                <div class="flex gap-2">
                    {actions}
                </div>
            </td>
        </tr>
        '''

    if not rows_html:
        rows_html = '''
        <tr>
            <td colspan="4">
                <div class="empty-state">
                    <h3>No Accounts Yet</h3>
                    <p>Process your first demo transcript to create an account.</p>
                    <a href="/process" class="btn btn-primary mt-4">Process Transcript</a>
                </div>
            </td>
        </tr>
        '''

    content = f'''
    <header class="main-header">
        <h1 class="page-title">Accounts</h1>
        <div class="header-actions">
            <a href="/process" class="btn btn-primary">
                {get_icons()["upload"]} Process New
            </a>
        </div>
    </header>

    <div class="main-body">
        <div class="card">
            <div class="card-body" style="padding:0;">
                <div class="table-container">
                    <table>
                        <thead>
                            <tr>
                                <th>Account</th>
                                <th>Services</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {rows_html}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Accounts", content, "accounts"))


@app.get("/account/{account_id}", response_class=HTMLResponse)
async def view_account(account_id: str, version: str = "v1"):
    """View account details."""
    versions = file_store.list_versions(account_id)
    if not versions:
        raise HTTPException(status_code=404, detail=f"Account not found: {account_id}")

    if version not in versions:
        version = versions[0]

    memo = file_store.load_account_memo(account_id, version)
    spec = file_store.load_agent_spec(account_id, version)

    if not memo:
        raise HTTPException(status_code=404, detail=f"Account memo not found: {account_id} ({version})")

    company_name = memo.get("company_name", account_id)

    # Version tabs
    version_tabs = ""
    for v in versions:
        active = "active" if v == version else ""
        version_tabs += f'<a href="/account/{account_id}?version={v}" class="btn btn-sm {"btn-primary" if active else "btn-outline"}">{v.upper()}</a>'

    if "v2" in versions:
        version_tabs += f'<a href="/account/{account_id}/diff" class="btn btn-sm btn-outline" style="margin-left:0.5rem;">View Diff</a>'

    # Summary cards
    business_hours = memo.get("business_hours", {})
    hours_display = "Not specified"
    if business_hours:
        days = business_hours.get("days", [])
        start = business_hours.get("start", "")
        end = business_hours.get("end", "")
        if days and start and end:
            hours_display = f"{days[0][:3]}-{days[-1][:3] if len(days) > 1 else days[0][:3]}, {start} - {end}"

    services = memo.get("services_supported", [])
    contacts = memo.get("emergency_routing_rules", {}).get("contacts", [])
    questions = memo.get("questions_or_unknowns", [])

    # Questions section
    questions_html = ""
    if questions:
        questions_list = "".join(f'<li style="margin-bottom:0.5rem;">{q}</li>' for q in questions)
        questions_html = f'''
        <div class="card" style="border-left:4px solid var(--warning);">
            <div class="card-header">
                <span class="card-title">Questions / Unknowns ({len(questions)})</span>
            </div>
            <div class="card-body">
                <ul style="margin:0;padding-left:1.5rem;">
                    {questions_list}
                </ul>
            </div>
        </div>
        '''

    content = f'''
    <header class="main-header">
        <h1 class="page-title">{company_name}</h1>
        <div class="header-actions">
            {version_tabs}
            <button onclick="deleteAccount('{account_id}')" class="btn btn-outline" style="color:var(--danger);margin-left:1rem;">
                {get_icons()["trash"]} Delete
            </button>
        </div>
    </header>

    <div class="main-body">
        <div class="breadcrumb">
            <a href="/">Dashboard</a>
            <span class="breadcrumb-separator">/</span>
            <a href="/accounts">Accounts</a>
            <span class="breadcrumb-separator">/</span>
            <span>{company_name}</span>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-label">Business Hours</div>
                <div style="font-size:0.9375rem;margin-top:0.25rem;">{hours_display}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Services</div>
                <div style="font-size:0.9375rem;margin-top:0.25rem;">{len(services)} service(s)</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Emergency Contacts</div>
                <div style="font-size:0.9375rem;margin-top:0.25rem;">{len(contacts)} contact(s)</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Version</div>
                <div class="stat-value">{version.upper()}</div>
            </div>
        </div>

        {questions_html}

        <div class="tabs">
            <button class="tab active" data-tab="memo" onclick="showTab('memo')">Account Memo</button>
            <button class="tab" data-tab="spec" onclick="showTab('spec')">Agent Spec</button>
        </div>

        <div data-tab-content="memo">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Account Memo ({version})</span>
                </div>
                <div class="card-body">
                    <div class="json-viewer"><pre>{format_json_html(memo)}</pre></div>
                </div>
            </div>
        </div>

        <div data-tab-content="spec" style="display:none;">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Agent Spec ({version})</span>
                </div>
                <div class="card-body">
                    <div class="json-viewer"><pre>{format_json_html(spec) if spec else "No agent spec available"}</pre></div>
                </div>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page(company_name, content, "accounts"))


@app.get("/account/{account_id}/diff", response_class=HTMLResponse)
async def view_diff(account_id: str):
    """View the diff between v1 and v2."""
    v1_memo = file_store.load_account_memo(account_id, "v1")
    v2_memo = file_store.load_account_memo(account_id, "v2")

    if not v1_memo:
        raise HTTPException(status_code=404, detail=f"V1 memo not found: {account_id}")
    if not v2_memo:
        raise HTTPException(status_code=404, detail=f"V2 memo not found: {account_id}")

    changelog = file_store.load_changelog(account_id, "v2")
    if not changelog:
        changes = compare_memos(v1_memo, v2_memo)
        changelog = {
            "summary": f"{len(changes)} change(s) detected",
            "changes": changes,
            "statistics": {"total_changes": len(changes)},
        }

    company_name = v2_memo.get("company_name", account_id)

    # Format changes
    changes_html = ""
    for change in changelog.get("changes", []):
        field = change.get("field", "unknown")
        change_type = change.get("change_type", change.get("type", "modified"))

        old_val = change.get("previous_value", change.get("old_value", ""))
        new_val = change.get("new_value", "")

        old_html = f'<div class="diff-old">{json.dumps(old_val) if not isinstance(old_val, str) else old_val}</div>' if old_val else ""
        new_html = f'<div class="diff-new">{json.dumps(new_val) if not isinstance(new_val, str) else new_val}</div>' if new_val else ""

        changes_html += f'''
        <div class="diff-item">
            <div class="diff-field">{field}<span class="diff-type">{change_type}</span></div>
            {old_html}
            {new_html}
        </div>
        '''

    if not changes_html:
        changes_html = '<div class="empty-state"><p>No changes detected between V1 and V2</p></div>'

    stats = changelog.get("statistics", {})
    total_changes = stats.get("total_changes", len(changelog.get("changes", [])))
    resolved = changelog.get("questions_resolved", [])

    content = f'''
    <header class="main-header">
        <h1 class="page-title">V1 → V2 Changes</h1>
        <div class="header-actions">
            <a href="/account/{account_id}?version=v1" class="btn btn-sm btn-outline">View V1</a>
            <a href="/account/{account_id}?version=v2" class="btn btn-sm btn-primary">View V2</a>
        </div>
    </header>

    <div class="main-body">
        <div class="breadcrumb">
            <a href="/">Dashboard</a>
            <span class="breadcrumb-separator">/</span>
            <a href="/accounts">Accounts</a>
            <span class="breadcrumb-separator">/</span>
            <a href="/account/{account_id}">{company_name}</a>
            <span class="breadcrumb-separator">/</span>
            <span>Diff</span>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-label">Total Changes</div>
                <div class="stat-value">{total_changes}</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Questions Resolved</div>
                <div class="stat-value">{len(resolved)}</div>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Changelog</span>
            </div>
            <div class="card-body">
                {changes_html}
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Summary</span>
            </div>
            <div class="card-body">
                <p>{changelog.get("summary", "No summary available.")}</p>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page(f"Diff - {company_name}", content, "accounts"))


@app.get("/process", response_class=HTMLResponse)
async def process_page():
    """Process transcript page."""
    accounts = file_store.list_accounts()

    # Build account options for onboarding
    account_options = ""
    for account_id in accounts:
        versions = file_store.list_versions(account_id)
        if "v1" in versions and "v2" not in versions:
            memo = file_store.load_account_memo(account_id, "v1")
            name = memo.get("company_name", account_id) if memo else account_id
            account_options += f'<option value="{account_id}">{name}</option>'

    content = f'''
    <header class="main-header">
        <h1 class="page-title">Process Transcript</h1>
    </header>

    <div class="main-body">
        <div class="tabs">
            <button class="tab active" data-tab="demo" onclick="showTab('demo')">Demo Call (V1)</button>
            <button class="tab" data-tab="onboarding" onclick="showTab('onboarding')">Onboarding Call (V2)</button>
        </div>

        <div data-tab-content="demo">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Process Demo Transcript</span>
                </div>
                <div class="card-body">
                    <form onsubmit="processDemo(event)">
                        <div class="form-group">
                            <label class="form-label">Account ID (optional)</label>
                            <input type="text" id="demo-account-id" class="form-input" placeholder="Leave blank to auto-generate">
                            <p class="form-help">A unique identifier for this account. Will be generated from company name if left blank.</p>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Transcript</label>
                            <div class="file-upload" style="margin-bottom:0.75rem;">
                                <div class="file-upload-icon">{get_icons()["upload"]}</div>
                                <div class="file-upload-text">
                                    <strong>Click to upload</strong> or drag and drop<br>
                                    <span class="text-sm text-muted">.txt files only</span>
                                </div>
                            </div>
                            <textarea id="demo-transcript" class="form-textarea" placeholder="Or paste the transcript here..." required></textarea>
                            <p class="form-help">Paste the demo call transcript or upload a .txt file.</p>
                        </div>

                        <button type="submit" class="btn btn-primary btn-lg">
                            {get_icons()["process"]} Process Demo
                        </button>
                    </form>
                </div>
            </div>
        </div>

        <div data-tab-content="onboarding" style="display:none;">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Process Onboarding Transcript</span>
                </div>
                <div class="card-body">
                    <form onsubmit="processOnboarding(event)">
                        <div class="form-group">
                            <label class="form-label">Select Account</label>
                            <select id="onboarding-account-id" class="form-select" required>
                                <option value="">-- Select an account --</option>
                                {account_options}
                            </select>
                            <p class="form-help">Select the account that had the onboarding call. Only V1-only accounts are shown.</p>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Transcript</label>
                            <div class="file-upload" style="margin-bottom:0.75rem;">
                                <div class="file-upload-icon">{get_icons()["upload"]}</div>
                                <div class="file-upload-text">
                                    <strong>Click to upload</strong> or drag and drop<br>
                                    <span class="text-sm text-muted">.txt files only</span>
                                </div>
                            </div>
                            <textarea id="onboarding-transcript" class="form-textarea" placeholder="Or paste the transcript here..." required></textarea>
                        </div>

                        <button type="submit" class="btn btn-success btn-lg">
                            {get_icons()["process"]} Process Onboarding
                        </button>
                    </form>
                </div>
            </div>

            {"" if account_options else '''
            <div class="card">
                <div class="card-body">
                    <div class="empty-state">
                        <h3>No V1 Accounts Available</h3>
                        <p>Process a demo transcript first to create a V1 account.</p>
                    </div>
                </div>
            </div>
            '''}
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Process Transcript", content, "process"))


@app.get("/audio", response_class=HTMLResponse)
async def audio_page():
    """Audio → Transcript (Whisper) page."""
    available, backend = check_whisper_available()
    icons = get_icons()

    backend_status = "Available" if available else "Not installed"
    backend_detail = backend if available else "none"

    supported_ext = ", ".join(sorted(WHISPER_AUDIO_EXTENSIONS))

    content = f'''
    <header class="main-header">
        <h1 class="page-title">Audio → Transcript (Whisper)</h1>
    </header>

    <div class="main-body">
        <div class="grid grid-2">
            <div class="card">
                <div class="card-header flex items-center justify-between">
                    <span class="card-title">Upload Audio</span>
                    <span class="badge badge-info">Backend: {backend_detail} ({backend_status})</span>
                </div>
                <div class="card-body">
                    <form id="audio-form" onsubmit="transcribeAudio(event)" enctype="multipart/form-data">
                        <div class="form-group">
                            <label class="form-label">Call Type</label>
                            <div class="flex gap-4">
                                <label class="radio-label">
                                    <input type="radio" name="call_type" value="demo" checked>
                                    <span>Demo (v1)</span>
                                </label>
                                <label class="radio-label">
                                    <input type="radio" name="call_type" value="onboarding">
                                    <span>Onboarding (v2)</span>
                                </label>
                            </div>
                            <p class="form-help">Determines whether transcripts go to <code>data/transcripts/demo/</code> or <code>data/transcripts/onboarding/</code>.</p>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Audio File</label>
                            <input type="file" name="audio" accept="{','.join(sorted(WHISPER_AUDIO_EXTENSIONS))}" required class="form-input">
                            <p class="form-help">Supported: {supported_ext}</p>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Model Size</label>
                            <select name="model" class="form-select">
                                <option value="tiny">tiny (fastest)</option>
                                <option value="base" selected>base (recommended)</option>
                                <option value="small">small</option>
                                <option value="medium">medium</option>
                                <option value="large">large</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label class="form-label">Backend</label>
                            <select name="backend" class="form-select">
                                <option value="auto" selected>Auto-detect</option>
                                <option value="faster-whisper">faster-whisper</option>
                                <option value="openai-whisper">openai-whisper</option>
                            </select>
                            <p class="form-help">Leave as "Auto" to use the best available backend.</p>
                        </div>

                        <button type="submit" class="btn btn-primary btn-lg">
                            {icons["audio"]} Transcribe Audio
                        </button>
                    </form>
                </div>
            </div>

            <div class="card">
                <div class="card-header">
                    <span class="card-title">How It Works</span>
                </div>
                <div class="card-body">
                    <ol class="list">
                        <li>Upload an audio file for a demo or onboarding call.</li>
                        <li>The server saves it under <code>data/raw_audio/&lt;type&gt;/</code>.</li>
                        <li>Whisper runs locally and writes a <code>.txt</code> transcript to <code>data/transcripts/&lt;type&gt;/</code>.</li>
                        <li>You can then process the transcript from the "Process Transcript" page to generate <code>agent_spec.json</code>.</li>
                    </ol>
                    <p class="mt-4 text-sm text-muted">
                        See <code>docs/WHISPER_TRANSCRIPTION.md</code> for CLI usage and installation details.
                    </p>
                </div>
            </div>
        </div>

        <div class="card mt-4">
            <div class="card-header">
                <span class="card-title">Last Transcription Result</span>
            </div>
            <div class="card-body">
                <pre id="audio-result" class="code-block code-block-sm">No transcription yet.</pre>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Audio → Transcript", content, "audio"))


@app.get("/tasks", response_class=HTMLResponse)
async def tasks_page():
    """Tasks management page."""
    all_tasks = task_tracker.local.tasks.get("tasks", [])
    pending = [t for t in all_tasks if t.get("status") == "pending"]
    completed = [t for t in all_tasks if t.get("status") == "completed"]

    def format_task(task, show_checkbox=True):
        checkbox = f'''<input type="checkbox" class="task-checkbox"
            {"checked" if task["status"] == "completed" else ""}
            onchange="updateTaskStatus('{task["id"]}', this.checked ? 'completed' : 'pending')">''' if show_checkbox else ""

        questions_html = ""
        if task.get("questions"):
            questions_html = f'''
            <div class="mt-2">
                <span class="badge badge-warning">{len(task["questions"])} questions</span>
            </div>
            '''

        return f'''
        <div class="task-item">
            {checkbox}
            <div class="task-content">
                <div class="task-title">{task["title"]}</div>
                <div class="task-meta">
                    {task["account_id"]} &middot; {task["version"]} &middot; {task.get("type", "unknown")}
                </div>
                {questions_html}
            </div>
            <div class="task-actions">
                <a href="/account/{task['account_id']}" class="btn btn-sm btn-outline">View Account</a>
            </div>
        </div>
        '''

    pending_html = "".join(format_task(t) for t in pending) or '<div class="empty-state"><p>No pending tasks</p></div>'
    completed_html = "".join(format_task(t, show_checkbox=True) for t in completed[:10]) or '<div class="empty-state"><p>No completed tasks</p></div>'

    content = f'''
    <header class="main-header">
        <h1 class="page-title">Tasks</h1>
        <div class="header-actions">
            <span class="badge badge-primary">{len(pending)} pending</span>
            <span class="badge badge-success" style="margin-left:0.5rem;">{len(completed)} completed</span>
        </div>
    </header>

    <div class="main-body">
        <div class="card">
            <div class="card-header">
                <span class="card-title">Pending Tasks</span>
            </div>
            <div class="card-body" style="padding:0;">
                {pending_html}
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Recently Completed</span>
            </div>
            <div class="card-body" style="padding:0;">
                {completed_html}
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Tasks", content, "tasks"))


@app.get("/settings", response_class=HTMLResponse)
async def settings_page():
    """Settings and system health page."""
    summary = task_tracker.get_summary()
    integrations = summary.get("integrations", {})

    def status_badge(enabled):
        if enabled:
            return '<span class="badge badge-success">Enabled</span>'
        return '<span class="badge badge-gray">Disabled</span>'

    # Check LLM status
    try:
        llm_available = processor.extractor.llm_extractor.is_available
    except:
        llm_available = False

    content = f'''
    <header class="main-header">
        <h1 class="page-title">Settings</h1>
        <div class="header-actions">
            <button onclick="refreshHealth()" class="btn btn-outline">
                {get_icons()["refresh"]} Refresh Status
            </button>
        </div>
    </header>

    <div class="main-body">
        <div class="card">
            <div class="card-header">
                <span class="card-title">System Health</span>
            </div>
            <div class="card-body">
                <table>
                    <tbody>
                        <tr>
                            <td style="font-weight:500;">LLM (Ollama)</td>
                            <td><span data-health="llm_available" class="badge {"badge-success" if llm_available else "badge-gray"}">{"Available" if llm_available else "Unavailable"}</span></td>
                            <td class="text-muted text-sm">Used for intelligent transcript extraction</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">File Storage</td>
                            <td><span class="badge badge-success">Active</span></td>
                            <td class="text-muted text-sm">outputs/accounts/</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Task Tracker</td>
                            <td><span class="badge badge-success">Active</span></td>
                            <td class="text-muted text-sm">outputs/tasks.json</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Integrations</span>
            </div>
            <div class="card-body">
                <table>
                    <tbody>
                        <tr>
                            <td style="font-weight:500;">GitHub Issues</td>
                            <td>{status_badge(integrations.get("github_enabled", False))}</td>
                            <td class="text-muted text-sm">Set GITHUB_TOKEN and GITHUB_REPO env vars</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Trello</td>
                            <td>{status_badge(integrations.get("trello_enabled", False))}</td>
                            <td class="text-muted text-sm">Set TRELLO_API_KEY, TRELLO_TOKEN, TRELLO_LIST_ID</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Mock Webhook</td>
                            <td>{status_badge(integrations.get("mock_webhook_enabled", False))}</td>
                            <td class="text-muted text-sm">Set MOCK_WEBHOOK_URL env var</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Asana Mock</td>
                            <td>{status_badge(integrations.get("asana_mock_enabled", True))}</td>
                            <td class="text-muted text-sm">Always enabled (simulation mode)</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Statistics</span>
            </div>
            <div class="card-body">
                <div class="stats-grid">
                    <div class="stat-card">
                        <div class="stat-label">Total Accounts</div>
                        <div class="stat-value">{len(file_store.list_accounts())}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Total Tasks</div>
                        <div class="stat-value">{summary.get("total", 0)}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Pending Tasks</div>
                        <div class="stat-value">{summary.get("pending", 0)}</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Completed Tasks</div>
                        <div class="stat-value">{summary.get("completed", 0)}</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Environment</span>
            </div>
            <div class="card-body">
                <table>
                    <tbody>
                        <tr>
                            <td style="font-weight:500;">Output Directory</td>
                            <td class="text-muted">outputs/accounts/</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Templates Directory</td>
                            <td class="text-muted">templates/</td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Transcripts Directory</td>
                            <td class="text-muted">data/transcripts/</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Workflow Orchestrator (n8n)</span>
            </div>
            <div class="card-body">
                <p class="text-sm text-muted mb-4">
                    n8n runs the same Clara pipelines via webhooks. Use it when you want to trigger demo/onboarding
                    processing from external systems instead of this UI.
                </p>
                <table>
                    <tbody>
                        <tr>
                            <td style="font-weight:500;">n8n Dashboard</td>
                            <td>
                                <a href="http://localhost:5678" target="_blank" class="link">
                                    Open n8n (localhost:5678)
                                </a>
                            </td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Demo → V1 Workflow</td>
                            <td class="text-sm text-muted">
                                Workflow name: <code>Clara AI - Demo to V1 Pipeline</code><br>
                                Triggered via webhook ID <code>clara-demo-webhook</code>
                            </td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Onboarding → V2 Workflow</td>
                            <td class="text-sm text-muted">
                                Workflow name: <code>Clara AI - Onboarding to V2 Pipeline</code><br>
                                Triggered via webhook ID <code>clara-onboarding-webhook</code>
                            </td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Docs</td>
                            <td class="text-sm text-muted">
                                See <code>docs/N8N_WORKFLOW_GUIDE.md</code> in this repo for exact curl examples and setup steps.
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <span class="card-title">Retell Integration</span>
            </div>
            <div class="card-body">
                <p class="text-sm text-muted mb-4">
                    Clara generates Retell-compatible agent specs for each account. Import these into Retell to run the
                    live voice agent.
                </p>
                <table>
                    <tbody>
                        <tr>
                            <td style="font-weight:500;">Retell Dashboard</td>
                            <td>
                                <a href="https://app.retellai.com" target="_blank" class="link">
                                    Open Retell (app.retellai.com)
                                </a>
                            </td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Agent Spec Location</td>
                            <td class="text-sm text-muted">
                                <code>outputs/accounts/&lt;account_id&gt;/v1/agent_spec.json</code><br>
                                <code>outputs/accounts/&lt;account_id&gt;/v2/agent_spec.json</code>
                            </td>
                        </tr>
                        <tr>
                            <td style="font-weight:500;">Import Guide</td>
                            <td class="text-sm text-muted">
                                Open <code>docs/RETELL_IMPORT_GUIDE.md</code> in your editor for step-by-step instructions
                                on pasting the generated <code>system_prompt</code> and configuring call handling.
                            </td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
    </div>
    '''

    return HTMLResponse(generate_page("Settings", content, "settings"))


# ==================== API ENDPOINTS ====================

class TranscriptSaveRequest(BaseModel):
    content: str
    type: str  # "demo" or "onboarding"
    account_id: Optional[str] = None


class ProcessDemoRequest(BaseModel):
    transcript_path: str
    account_id: Optional[str] = None


class ProcessOnboardingRequest(BaseModel):
    transcript_path: str
    account_id: str


class TaskStatusUpdate(BaseModel):
    status: str


@app.post("/api/transcribe-audio")
async def api_transcribe_audio(
    call_type: str = Form(...),
    model: str = Form("base"),
    backend: str = Form("auto"),
    audio: UploadFile = File(...)
):
    """Transcribe a single uploaded audio file using Whisper."""
    available, detected_backend = check_whisper_available()
    if not available:
        raise HTTPException(
            status_code=400,
            detail="Whisper is not installed. Install faster-whisper or openai-whisper (see docs/WHISPER_TRANSCRIPTION.md).",
        )

    ext = Path(audio.filename).suffix.lower()
    if ext not in WHISPER_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format: {ext}. Supported: {', '.join(sorted(WHISPER_AUDIO_EXTENSIONS))}",
        )

    if call_type not in {"demo", "onboarding"}:
        raise HTTPException(status_code=400, detail="call_type must be 'demo' or 'onboarding'.")

    # Save uploaded file to raw audio directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    raw_dir = Path("data/raw_audio") / call_type
    raw_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{Path(audio.filename).stem}_{timestamp}{ext}"
    raw_path = raw_dir / safe_name

    contents = await audio.read()
    raw_path.write_bytes(contents)

    # Run Whisper batch processing on this single file
    output_dir = Path("data/transcripts") / call_type
    backend_arg = None if backend == "auto" else backend

    try:
        result = whisper_process_batch(
            input_path=raw_path,
            output_dir=output_dir,
            model_size=model,
            language="en",
            backend=backend_arg,
        )
    except Exception as e:
        logger.error(f"Whisper transcription error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

    processed = result.get("processed", [])
    if not processed:
        error_msg = result.get("error", "No files were transcribed.")
        raise HTTPException(status_code=500, detail=error_msg)

    first = processed[0]

    return {
        "success": True,
        "input": first["input"],
        "output": first["output"],
        "length": first["length"],
        "summary_file": str(output_dir / "_transcription_summary.json"),
        "call_type": call_type,
        "backend_used": detected_backend if backend == "auto" else backend,
    }


@app.post("/api/save-transcript")
async def save_transcript(request: TranscriptSaveRequest):
    """Save a transcript to a file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    account_part = f"_{request.account_id}" if request.account_id else ""
    filename = f"{request.type}{account_part}_{timestamp}.txt"

    dir_path = Path(f"data/transcripts/{request.type}")
    dir_path.mkdir(parents=True, exist_ok=True)

    file_path = dir_path / filename
    file_path.write_text(request.content, encoding="utf-8")

    return {"file_path": str(file_path)}


@app.post("/api/process-demo")
async def api_process_demo(request: ProcessDemoRequest):
    """Process a demo transcript."""
    try:
        result = processor.process_demo(request.transcript_path, request.account_id)
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error processing demo: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/process-onboarding")
async def api_process_onboarding(request: ProcessOnboardingRequest):
    """Process an onboarding transcript."""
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


@app.get("/api/accounts")
async def api_list_accounts():
    """List all accounts."""
    accounts = file_store.list_accounts()
    result = []
    for account_id in accounts:
        versions = file_store.list_versions(account_id)
        result.append({
            "account_id": account_id,
            "versions": versions
        })
    return {"accounts": result}


@app.get("/api/accounts/{account_id}")
async def api_get_account(account_id: str, version: str = "v1"):
    """Get account details."""
    memo = file_store.load_account_memo(account_id, version)
    if not memo:
        raise HTTPException(status_code=404, detail=f"Account not found: {account_id} ({version})")

    spec = file_store.load_agent_spec(account_id, version)
    changelog = file_store.load_changelog(account_id, version) if version != "v1" else None

    return {
        "account_id": account_id,
        "version": version,
        "account_memo": memo,
        "agent_spec": spec,
        "changelog": changelog
    }


@app.post("/api/n8n/demo")
async def api_n8n_demo(request: ProcessDemoRequest):
    """
    Trigger the n8n Demo → V1 workflow from the dashboard.

    This calls the production webhook /webhook/clara-demo-webhook on the n8n instance.
    """
    if httpx is None:
        raise HTTPException(status_code=500, detail="httpx is not installed; install it with `pip install httpx`.")

    url = os.environ.get("CLARA_N8N_DEMO_WEBHOOK", "http://localhost:5678/webhook/clara-demo-webhook")
    params = {
        "transcript_path": request.transcript_path,
        "account_id": request.account_id or "",
    }

    try:
        resp = httpx.get(url, params=params, timeout=10.0)
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"n8n demo webhook error {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.error(f"Error calling n8n demo webhook: {e}")
        raise HTTPException(status_code=502, detail=str(e))

    return {"success": True, "webhook": url, "params": params}


@app.post("/api/n8n/onboarding")
async def api_n8n_onboarding(request: ProcessOnboardingRequest):
    """
    Trigger the n8n Onboarding → V2 workflow from the dashboard.

    This calls the production webhook /webhook/clara-onboarding-webhook on the n8n instance.
    """
    if httpx is None:
        raise HTTPException(status_code=500, detail="httpx is not installed; install it with `pip install httpx`.")

    url = os.environ.get("CLARA_N8N_ONBOARD_WEBHOOK", "http://localhost:5678/webhook/clara-onboarding-webhook")
    params = {
        "transcript_path": request.transcript_path,
        "account_id": request.account_id,
    }

    try:
        resp = httpx.get(url, params=params, timeout=10.0)
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"n8n onboarding webhook error {resp.status_code}: {resp.text}")
    except Exception as e:
        logger.error(f"Error calling n8n onboarding webhook: {e}")
        raise HTTPException(status_code=502, detail=str(e))

    return {"success": True, "webhook": url, "params": params}


@app.delete("/api/accounts/{account_id}")
async def api_delete_account(account_id: str):
    """Delete an account."""
    success = file_store.delete_account(account_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Account not found: {account_id}")
    return {"status": "deleted", "account_id": account_id}


@app.patch("/api/tasks/{task_id}/status")
async def api_update_task_status(task_id: str, update: TaskStatusUpdate):
    """Update task status."""
    result = task_tracker.local.update_task_status(task_id, update.status)
    if not result:
        raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")

    # Re-export markdown
    task_tracker.local.export_markdown()

    return result


@app.get("/api/health")
async def api_health():
    """Health check endpoint."""
    try:
        llm_available = processor.extractor.llm_extractor.is_available
    except:
        llm_available = False

    return {
        "status": "healthy",
        "llm_available": llm_available,
        "accounts_count": len(file_store.list_accounts()),
        "pending_tasks": len(task_tracker.local.get_pending_tasks())
    }


# =============================================================================
# MODERN DASHBOARD ROUTES (Jinja2 Templates)
# =============================================================================

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_index(request: Request):
    """Modern dashboard index page."""
    accounts = file_store.list_accounts()
    pending_tasks = task_tracker.local.get_pending_tasks()

    # Get recent runs from the processor's run history
    runs = []
    runs_file = Path("outputs/runs.json")
    if runs_file.exists():
        try:
            runs = json.loads(runs_file.read_text())
        except:
            runs = []

    # Count versions
    v1_count = 0
    v2_count = 0
    for acc_id in accounts:
        versions = file_store.list_versions(acc_id)
        if "v1" in versions:
            v1_count += 1
        if "v2" in versions:
            v2_count += 1

    return templates.TemplateResponse("dashboard/index.html", {
        "request": request,
        "accounts_count": len(accounts),
        "pending_tasks_count": len(pending_tasks),
        "v1_count": v1_count,
        "v2_count": v2_count,
        "runs": runs[-10:] if runs else [],
        "pending_tasks": pending_tasks[:5],
        "total_runs": len(runs)
    })


@app.get("/dashboard/workflows", response_class=HTMLResponse)
async def dashboard_workflows(request: Request):
    """Visual workflow builder page."""
    # List workflow files
    workflow_files = list(workflows_dir.glob("*.json"))
    workflows_list = []

    for wf in workflow_files:
        try:
            data = json.loads(wf.read_text())
            workflows_list.append({
                "name": wf.stem,
                "filename": wf.name,
                "nodes_count": len(data.get("nodes", [])),
                "modified": datetime.fromtimestamp(wf.stat().st_mtime).isoformat()
            })
        except:
            workflows_list.append({
                "name": wf.stem,
                "filename": wf.name,
                "nodes_count": 0,
                "modified": None
            })

    return templates.TemplateResponse("dashboard/workflows.html", {
        "request": request,
        "workflows": workflows_list
    })


@app.get("/dashboard/batch", response_class=HTMLResponse)
async def dashboard_batch(request: Request):
    """Batch processing page."""
    # Get recent runs
    runs = []
    runs_file = Path("outputs/runs.json")
    if runs_file.exists():
        try:
            runs = json.loads(runs_file.read_text())
        except:
            runs = []

    return templates.TemplateResponse("dashboard/batch.html", {
        "request": request,
        "recent_runs": runs[-5:] if runs else []
    })


@app.get("/dashboard/audio", response_class=HTMLResponse)
async def dashboard_audio(request: Request):
    """Audio transcription page."""
    whisper_available = check_whisper_available()

    return templates.TemplateResponse("dashboard/audio.html", {
        "request": request,
        "whisper_available": whisper_available
    })


@app.get("/dashboard/tasks", response_class=HTMLResponse)
async def dashboard_tasks(request: Request):
    """Tasks management page."""
    pending_tasks = task_tracker.local.get_pending_tasks()
    completed_tasks = task_tracker.local.get_completed_tasks() if hasattr(task_tracker.local, 'get_completed_tasks') else []

    return templates.TemplateResponse("dashboard/tasks.html", {
        "request": request,
        "pending_tasks": pending_tasks,
        "completed_tasks": completed_tasks,
        "pending_count": len(pending_tasks),
        "completed_count": len(completed_tasks)
    })


@app.get("/dashboard/runs", response_class=HTMLResponse)
async def dashboard_runs(request: Request):
    """Run history page."""
    runs = []
    runs_file = Path("outputs/runs.json")
    if runs_file.exists():
        try:
            runs = json.loads(runs_file.read_text())
        except:
            runs = []

    # Sort by timestamp descending
    runs.sort(key=lambda x: x.get("timestamp", ""), reverse=True)

    return templates.TemplateResponse("dashboard/runs.html", {
        "request": request,
        "runs": runs,
        "total_runs": len(runs),
        "successful_runs": len([r for r in runs if r.get("status") == "success"]),
        "failed_runs": len([r for r in runs if r.get("status") == "error"])
    })


@app.get("/dashboard/accounts", response_class=HTMLResponse)
async def dashboard_accounts(request: Request):
    """Account management page."""
    accounts = file_store.list_accounts()
    accounts_data = []
    v1_count = 0
    v2_count = 0
    changelog_count = 0

    for acc_id in accounts:
        versions = file_store.list_versions(acc_id)
        has_v1 = "v1" in versions
        has_v2 = "v2" in versions

        if has_v1:
            v1_count += 1
        if has_v2:
            v2_count += 1

        # Check for changelog
        changelog_path = Path(f"changelog/{acc_id}_changelog.md")
        has_changelog = changelog_path.exists()
        if has_changelog:
            changelog_count += 1

        # Load memo for display info
        memo = file_store.load_account_memo(acc_id, "v2" if has_v2 else "v1")

        accounts_data.append({
            "account_id": acc_id,
            "company_name": memo.get("company_name", "") if memo else "",
            "has_v1": has_v1,
            "has_v2": has_v2,
            "has_changelog": has_changelog,
            "business_hours": memo.get("business_hours") if memo else None,
            "services_supported": memo.get("services_supported", []) if memo else [],
            "questions_or_unknowns": memo.get("questions_or_unknowns", []) if memo else []
        })

    return templates.TemplateResponse("dashboard/accounts.html", {
        "request": request,
        "accounts": accounts_data,
        "v1_count": v1_count,
        "v2_count": v2_count,
        "changelog_count": changelog_count
    })


@app.get("/dashboard/settings", response_class=HTMLResponse)
async def dashboard_settings(request: Request):
    """Settings page."""
    try:
        llm_available = processor.extractor.llm_extractor.is_available
    except:
        llm_available = False

    whisper_available = check_whisper_available()

    # Check n8n availability
    n8n_available = False
    if httpx:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get("http://localhost:5678/healthz", timeout=2.0)
                n8n_available = resp.status_code == 200
        except:
            pass

    return templates.TemplateResponse("dashboard/settings.html", {
        "request": request,
        "llm_available": llm_available,
        "whisper_available": whisper_available,
        "n8n_available": n8n_available,
        "github_token": bool(os.environ.get("GITHUB_TOKEN")),
        "trello_key": bool(os.environ.get("TRELLO_API_KEY")),
        "webhook_url": os.environ.get("WEBHOOK_URL", ""),
        "outputs_dir": str(Path("outputs/accounts").absolute()),
        "workflows_dir": str(workflows_dir.absolute()),
        "transcripts_dir": str(Path("data/transcripts").absolute())
    })


# =============================================================================
# WORKFLOW API ENDPOINTS (for visual workflow builder)
# =============================================================================

@app.get("/api/workflows")
async def api_list_workflows():
    """List all saved workflows."""
    workflow_files = list(workflows_dir.glob("*.json"))
    workflows_list = []

    for wf in workflow_files:
        try:
            data = json.loads(wf.read_text())
            workflows_list.append({
                "name": wf.stem,
                "filename": wf.name,
                "nodes": data.get("nodes", []),
                "connections": data.get("connections", []),
                "nodes_count": len(data.get("nodes", [])),
                "modified": datetime.fromtimestamp(wf.stat().st_mtime).isoformat()
            })
        except Exception as e:
            logger.error(f"Error loading workflow {wf.name}: {e}")

    return {"workflows": workflows_list}


class CreateWorkflowData(BaseModel):
    name: str
    nodes: List[Dict[str, Any]] = []
    connections: List[Dict[str, Any]] = []


@app.post("/api/workflows")
async def api_create_workflow(workflow: CreateWorkflowData):
    """Create a new workflow."""
    # Sanitize the name for use as filename
    safe_name = "".join(c for c in workflow.name if c.isalnum() or c in (' ', '-', '_')).strip()
    safe_name = safe_name.replace(' ', '_')

    if not safe_name:
        safe_name = f"workflow_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    workflow_path = workflows_dir / f"{safe_name}.json"

    # Check if workflow already exists
    counter = 1
    original_name = safe_name
    while workflow_path.exists():
        safe_name = f"{original_name}_{counter}"
        workflow_path = workflows_dir / f"{safe_name}.json"
        counter += 1

    try:
        data = {
            "name": safe_name,
            "nodes": workflow.nodes,
            "connections": workflow.connections,
            "created_at": datetime.now().isoformat(),
            "saved_at": datetime.now().isoformat()
        }
        workflow_path.write_text(json.dumps(data, indent=2))
        return {"success": True, "name": safe_name, "path": str(workflow_path)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating workflow: {str(e)}")


@app.get("/api/workflows/{name}")
async def api_get_workflow(name: str):
    """Get a specific workflow by name."""
    workflow_path = workflows_dir / f"{name}.json"

    if not workflow_path.exists():
        raise HTTPException(status_code=404, detail=f"Workflow not found: {name}")

    try:
        data = json.loads(workflow_path.read_text())
        return {
            "name": name,
            "nodes": data.get("nodes", []),
            "connections": data.get("connections", []),
            "modified": datetime.fromtimestamp(workflow_path.stat().st_mtime).isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading workflow: {str(e)}")


class WorkflowData(BaseModel):
    nodes: List[Dict[str, Any]]
    connections: List[Dict[str, Any]]


@app.put("/api/workflows/{name}")
async def api_save_workflow(name: str, workflow: WorkflowData):
    """Save a workflow."""
    workflow_path = workflows_dir / f"{name}.json"

    try:
        data = {
            "name": name,
            "nodes": workflow.nodes,
            "connections": workflow.connections,
            "saved_at": datetime.now().isoformat()
        }
        workflow_path.write_text(json.dumps(data, indent=2))
        return {"success": True, "name": name, "path": str(workflow_path)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving workflow: {str(e)}")


@app.delete("/api/workflows/{name}")
async def api_delete_workflow(name: str):
    """Delete a workflow."""
    workflow_path = workflows_dir / f"{name}.json"

    if not workflow_path.exists():
        raise HTTPException(status_code=404, detail=f"Workflow not found: {name}")

    try:
        workflow_path.unlink()
        return {"success": True, "deleted": name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error deleting workflow: {str(e)}")


@app.post("/api/workflows/{name}/execute")
async def api_execute_workflow(name: str):
    """Execute a workflow (triggers n8n webhook or runs locally)."""
    workflow_path = workflows_dir / f"{name}.json"

    if not workflow_path.exists():
        raise HTTPException(status_code=404, detail=f"Workflow not found: {name}")

    try:
        data = json.loads(workflow_path.read_text())
        nodes = data.get("nodes", [])

        # Find webhook triggers
        webhook_nodes = [n for n in nodes if n.get("type") == "webhook"]

        if webhook_nodes and httpx:
            # Try to execute via n8n webhook
            results = []
            async with httpx.AsyncClient() as client:
                for node in webhook_nodes:
                    url = node.get("config", {}).get("url", "")
                    if url:
                        try:
                            resp = await client.post(url, json={"triggered_from": "clara_dashboard"}, timeout=10.0)
                            results.append({
                                "node": node.get("id"),
                                "url": url,
                                "status": resp.status_code,
                                "response": resp.text[:200] if resp.text else ""
                            })
                        except Exception as e:
                            results.append({
                                "node": node.get("id"),
                                "url": url,
                                "error": str(e)
                            })

            return {"success": True, "execution": "webhook", "results": results}
        else:
            # No webhook nodes or httpx not available - just log
            return {
                "success": True,
                "execution": "simulated",
                "message": f"Workflow '{name}' with {len(nodes)} nodes would be executed. No webhook triggers found or httpx not available."
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error executing workflow: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*60)
    print("Clara AI Operations Dashboard")
    print("="*60)
    print("Starting server at: http://localhost:8080")
    print("="*60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8080)
