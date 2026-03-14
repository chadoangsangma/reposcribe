"use client";

import { useState } from "react";

interface RepoFormProps {
  onSubmit: (url: string) => void;
  isLoading: boolean;
}

export default function RepoForm({ onSubmit, isLoading }: RepoFormProps) {
  const [url, setUrl] = useState("");

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = url.trim();
    if (trimmed) {
      onSubmit(trimmed);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="w-full max-w-2xl">
      <div className="flex gap-3">
        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://github.com/owner/repo"
          required
          disabled={isLoading}
          className="flex-1 rounded-lg border border-border bg-card px-4 py-3 text-foreground
                     placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-accent
                     disabled:opacity-50 font-mono text-sm"
        />
        <button
          type="submit"
          disabled={isLoading || !url.trim()}
          className="rounded-lg bg-accent px-6 py-3 font-semibold text-white
                     hover:bg-accent-hover disabled:opacity-50 disabled:cursor-not-allowed
                     transition-colors text-sm"
        >
          {isLoading ? "Analyzing..." : "Analyze"}
        </button>
      </div>
    </form>
  );
}
