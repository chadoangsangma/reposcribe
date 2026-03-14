# chadoangsangma/reposcribe

> Auto-generated documentation for [https://github.com/chadoangsangma/reposcribe](https://github.com/chadoangsangma/reposcribe)

## Architecture Overview

RepoScribe is a full-stack application for analyzing GitHub repositories and generating AI-powered documentation. The backend is built with FastAPI (Python) and uses Anthropic's Claude API for document generation. It follows a modular architecture with clear separation between API routes, business logic services, data schemas, and persistence. The system clones public GitHub repositories, parses their contents, chunks large codebases for processing, and streams progress updates via Server-Sent Events (SSE). A SQLite database caches completed analyses to avoid redundant processing.

The frontend is built with Next.js 14+ using TypeScript and React, featuring a modern component-based architecture. It communicates with the backend REST API to submit repository URLs, display real-time progress updates through SSE streaming, and render generated documentation. The application supports analysis history browsing and cached result retrieval. The architecture emphasizes scalability through concurrent chunk processing, timeout handling, and efficient caching strategies.

## Services

### Pipeline Service

**File:** `backend/app/services/pipeline.py`

Orchestrates the entire repository analysis workflow. Coordinates cloning, parsing, chunking, and documentation generation. Manages progress callbacks for real-time status updates to clients via SSE streams.

### Repository Cloner

**File:** `backend/app/services/repo_cloner.py`

Handles cloning of public GitHub repositories to the local filesystem. Implements error handling for invalid URLs, network issues, and access problems. Uses temporary directories for isolation and cleanup.

### Repository Parser

**File:** `backend/app/services/repo_parser.py`

Traverses cloned repositories to extract relevant source files. Applies size and count limits, filters out binary files and common ignore patterns. Produces structured file content data for downstream processing.

### Chunker Service

**File:** `backend/app/services/chunker.py`

Splits large repository contents into manageable chunks for LLM processing. Respects token limits and ensures each chunk contains coherent code segments. Enables parallel processing of large codebases within API constraints.

### Documentation Generator

**File:** `backend/app/services/doc_generator.py`

Interfaces with Anthropic's Claude API to generate documentation from parsed repository chunks. Processes chunks concurrently, synthesizes per-module summaries, and produces final cohesive documentation including architecture overview, service descriptions, and API endpoints.

### Database Layer

**File:** `backend/app/database.py`

Manages SQLite persistence for analysis history and caching. Provides functions to create, retrieve, update analysis records, check for cached results, and list historical analyses with pagination support.

### API Routes

**File:** `backend/app/api/routes.py`

Defines FastAPI endpoints for repository analysis, SSE streaming, and history retrieval. Implements timeout handling, error management, cache checking, and progress event generation for real-time client updates.

### Frontend API Client

**File:** `frontend/app/lib/api.ts`

Provides TypeScript functions for communicating with the backend API. Handles HTTP requests, SSE event parsing, error handling, and type-safe interfaces for repository analysis and history operations.

### RepoForm Component

**File:** `frontend/app/components/RepoForm.tsx`

React component for GitHub repository URL input and submission. Validates user input, triggers analysis requests, and manages form state including loading and error conditions.

### DocViewer Component

**File:** `frontend/app/components/DocViewer.tsx`

Displays generated documentation with formatted sections for architecture overview, service descriptions, and API endpoints. Renders markdown-like content with proper styling and structure.

### History Component

**File:** `frontend/app/components/History.tsx`

Shows list of past repository analyses with status indicators. Allows users to view cached results and track analysis history with pagination support.

### LoadingState Component

**File:** `frontend/app/components/LoadingState.tsx`

Displays real-time progress updates during repository analysis. Shows current step, status messages, and loading indicators based on SSE progress events from the backend.

## API Endpoints

| Method | Path | Description | File |
|--------|------|-------------|------|
| `POST` | `/api/analyze-repo` | Analyzes a GitHub repository and returns generated documentation. Checks cache first, then performs full analysis if needed. Returns complete documentation or error details. Supports backwards compatibility for simple clients. | `backend/app/api/routes.py` |
| `POST` | `/api/analyze-repo/stream` | Streams repository analysis progress via Server-Sent Events (SSE). Sends real-time progress updates during cloning, parsing, chunking, and documentation generation. Returns final documentation or error as the last event. Checks cache first for immediate response. | `backend/app/api/routes.py` |
| `GET` | `/api/analyses` | Lists past repository analyses with pagination support. Returns analysis summaries including repository URL, status, timestamps. Accepts limit (1-100, default 20) and offset (default 0) query parameters. | `backend/app/api/routes.py` |
| `GET` | `/api/analyses/{analysis_id}` | Retrieves a specific analysis by ID. Returns analysis metadata, status, timestamps, and full documentation if completed. Includes error details for failed analyses. | `backend/app/api/routes.py` |
| `GET` | `/health` | Health check endpoint returning application status. Used for monitoring and readiness probes. | `backend/app/main.py` |

---
*Generated by RepoScribe*
