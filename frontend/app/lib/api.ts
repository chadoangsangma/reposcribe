export interface ServiceDescription {
  name: string;
  file_path: string;
  description: string;
}

export interface ApiEndpoint {
  method: string;
  path: string;
  description: string;
  file_path: string;
}

export interface GeneratedDocs {
  architecture_overview: string;
  service_descriptions: ServiceDescription[];
  api_endpoints: ApiEndpoint[];
}

export interface AnalyzeRepoResponse {
  repo_url: string;
  documentation: GeneratedDocs;
  cached?: boolean;
}

export interface ProgressEvent {
  step: string;
  message: string;
  chunk?: string;
  current?: number;
  total?: number;
  chunks?: string[];
}

export interface ApiError {
  detail: string;
}

export interface AnalysisSummary {
  id: string;
  repo_url: string;
  status: string;
  created_at: string;
  completed_at: string | null;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/**
 * Stream repo analysis via SSE. Calls onProgress for each step,
 * then resolves with the final documentation.
 */
export async function analyzeRepoStream(
  repoUrl: string,
  onProgress: (event: ProgressEvent) => void,
): Promise<AnalyzeRepoResponse> {
  const res = await fetch(`${API_BASE}/api/analyze-repo/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repo_url: repoUrl }),
  });

  if (!res.ok) {
    const body: ApiError = await res.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(body.detail);
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";
  let result: AnalyzeRepoResponse | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // Parse SSE events from buffer
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      const lines = part.split("\n");
      let eventType = "";
      let data = "";

      for (const line of lines) {
        if (line.startsWith("event: ")) eventType = line.slice(7);
        else if (line.startsWith("data: ")) data = line.slice(6);
      }

      if (!eventType || !data) continue;

      const parsed = JSON.parse(data);

      if (eventType === "progress") {
        onProgress(parsed as ProgressEvent);
      } else if (eventType === "result") {
        result = parsed as AnalyzeRepoResponse;
      } else if (eventType === "error") {
        throw new Error(parsed.detail);
      }
    }
  }

  if (!result) throw new Error("Stream ended without a result");
  return result;
}

export async function fetchHistory(): Promise<AnalysisSummary[]> {
  const res = await fetch(`${API_BASE}/api/analyses`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchAnalysis(id: string): Promise<AnalyzeRepoResponse | null> {
  const res = await fetch(`${API_BASE}/api/analyses/${id}`);
  if (!res.ok) return null;
  const data = await res.json();
  if (data.status !== "completed" || !data.documentation) return null;
  return {
    repo_url: data.repo_url,
    documentation: data.documentation,
    cached: true,
  };
}
