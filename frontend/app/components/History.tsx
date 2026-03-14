"use client";

import { useEffect, useState } from "react";
import { fetchHistory, fetchAnalysis, type AnalysisSummary, type AnalyzeRepoResponse } from "@/app/lib/api";

interface HistoryProps {
  onSelect: (result: AnalyzeRepoResponse) => void;
  refreshKey: number;
}

export default function History({ onSelect, refreshKey }: HistoryProps) {
  const [items, setItems] = useState<AnalysisSummary[]>([]);

  useEffect(() => {
    fetchHistory().then(setItems);
  }, [refreshKey]);

  if (items.length === 0) return null;

  async function handleClick(item: AnalysisSummary) {
    if (item.status !== "completed") return;
    const result = await fetchAnalysis(item.id);
    if (result) onSelect(result);
  }

  function formatDate(iso: string) {
    return new Date(iso).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function repoName(url: string) {
    return url.replace("https://github.com/", "");
  }

  return (
    <div className="w-full max-w-2xl mt-10">
      <h2 className="text-sm font-semibold text-muted mb-3">Recent Analyses</h2>
      <div className="space-y-2">
        {items.map((item) => (
          <button
            key={item.id}
            onClick={() => handleClick(item)}
            disabled={item.status !== "completed"}
            className="w-full flex items-center justify-between rounded-lg border border-border
                       bg-card px-4 py-3 text-left transition-colors
                       hover:border-accent/40 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <div className="min-w-0">
              <p className="text-sm font-mono truncate">{repoName(item.repo_url)}</p>
              <p className="text-xs text-muted mt-0.5">{formatDate(item.created_at)}</p>
            </div>
            <span
              className={`shrink-0 ml-3 text-xs px-2 py-0.5 rounded-full font-medium ${
                item.status === "completed"
                  ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200"
                  : item.status === "failed"
                    ? "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200"
                    : "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200"
              }`}
            >
              {item.status}
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
