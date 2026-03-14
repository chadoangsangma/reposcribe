import type { ProgressEvent } from "@/app/lib/api";

interface LoadingStateProps {
  progress: ProgressEvent | null;
}

const STEP_ORDER = ["cloning", "parsing", "chunked", "summarizing", "combining", "done"];

const STEP_LABELS: Record<string, string> = {
  cloning: "Cloning repository",
  parsing: "Analyzing structure",
  chunked: "Planning chunks",
  summarizing: "Summarizing code",
  combining: "Generating final docs",
  done: "Done",
};

export default function LoadingState({ progress }: LoadingStateProps) {
  const currentStep = progress?.step ?? "cloning";
  const currentIdx = STEP_ORDER.indexOf(currentStep);

  return (
    <div className="w-full max-w-3xl space-y-6">
      {/* Step indicators */}
      <div className="space-y-3">
        {STEP_ORDER.filter((s) => s !== "done").map((step, idx) => {
          const isActive = idx === currentIdx;
          const isComplete = idx < currentIdx;

          return (
            <div key={step} className="flex items-center gap-3">
              {/* Icon */}
              {isComplete ? (
                <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-white">
                  <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                </div>
              ) : isActive ? (
                <div className="flex h-6 w-6 shrink-0 items-center justify-center">
                  <svg className="h-5 w-5 animate-spin text-accent" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                </div>
              ) : (
                <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 border-border" />
              )}

              {/* Label */}
              <span className={`text-sm ${isActive ? "text-foreground font-medium" : isComplete ? "text-muted" : "text-muted/50"}`}>
                {STEP_LABELS[step]}
              </span>
            </div>
          );
        })}
      </div>

      {/* Live status message */}
      {progress?.message && (
        <div className="rounded-lg border border-border bg-card px-4 py-3">
          <p className="text-sm text-foreground/80 font-mono">{progress.message}</p>

          {/* Chunk progress bar */}
          {progress.current !== undefined && progress.total !== undefined && progress.total > 1 && (
            <div className="mt-2">
              <div className="h-1.5 w-full rounded-full bg-border overflow-hidden">
                <div
                  className="h-full rounded-full bg-accent transition-all duration-500"
                  style={{ width: `${(progress.current / progress.total) * 100}%` }}
                />
              </div>
              <p className="text-xs text-muted mt-1">
                {progress.current} of {progress.total} sections
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
