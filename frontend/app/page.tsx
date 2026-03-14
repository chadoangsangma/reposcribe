"use client";

import { useState } from "react";
import RepoForm from "@/app/components/RepoForm";
import LoadingState from "@/app/components/LoadingState";
import DocViewer from "@/app/components/DocViewer";
import History from "@/app/components/History";
import { analyzeRepoStream, type AnalyzeRepoResponse, type ProgressEvent } from "@/app/lib/api";

export default function Home() {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalyzeRepoResponse | null>(null);
  const [progress, setProgress] = useState<ProgressEvent | null>(null);
  const [historyKey, setHistoryKey] = useState(0);

  async function handleSubmit(repoUrl: string) {
    setIsLoading(true);
    setError(null);
    setResult(null);
    setProgress(null);

    try {
      const data = await analyzeRepoStream(repoUrl, (event) => {
        setProgress(event);
      });
      setResult(data);
      setHistoryKey((k) => k + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setIsLoading(false);
      setProgress(null);
    }
  }

  function handleHistorySelect(cached: AnalyzeRepoResponse) {
    setResult(cached);
    setError(null);
  }

  function handleBack() {
    setResult(null);
    setError(null);
    setHistoryKey((k) => k + 1);
  }

  return (
    <main className="min-h-screen flex flex-col items-center px-4 py-16">
      <div className="text-center mb-10">
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
          Repo Docs AI
        </h1>
        <p className="mt-2 text-muted text-sm max-w-md mx-auto">
          Paste a public GitHub repository URL to generate architecture docs,
          service descriptions, and API endpoint documentation.
        </p>
      </div>

      <RepoForm onSubmit={handleSubmit} isLoading={isLoading} />

      {error && (
        <div className="mt-6 w-full max-w-2xl rounded-lg border border-error/30 bg-error-bg px-4 py-3 text-sm text-error">
          {error}
        </div>
      )}

      <div className="mt-10 w-full flex justify-center">
        {isLoading && <LoadingState progress={progress} />}
        {result && (
          <DocViewer
            repoUrl={result.repo_url}
            docs={result.documentation}
            onBack={handleBack}
          />
        )}
      </div>

      {!isLoading && !result && (
        <History onSelect={handleHistorySelect} refreshKey={historyKey} />
      )}
    </main>
  );
}
