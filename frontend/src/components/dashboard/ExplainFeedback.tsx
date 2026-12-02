"use client";

import * as React from "react";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { api } from "@/lib/api";

interface ExplainFeedbackProps {
  evidence: Record<string, unknown>;
  dashboardId?: string;
  chartId?: string;
}

type Verdict = "up" | "down";

/** Thumbs up/down plus optional note. Stores the full Evidence snapshot locally. */
export function ExplainFeedback({ evidence, dashboardId, chartId }: ExplainFeedbackProps) {
  const [verdict, setVerdict] = React.useState<Verdict | null>(null);
  const [note, setNote] = React.useState("");
  const [status, setStatus] = React.useState<"idle" | "saving" | "saved" | "error">("idle");

  const submit = async () => {
    if (!verdict) return;
    setStatus("saving");
    try {
      await api.submitExplainFeedback({
        verdict,
        note: note.trim() || undefined,
        evidence,
        dashboard_id: dashboardId,
        chart_id: chartId,
      });
      setStatus("saved");
    } catch {
      setStatus("error");
    }
  };

  const btn = (v: Verdict, label: string, Icon: typeof ThumbsUp) => (
    <button
      type="button"
      data-testid={`feedback-${v}`}
      aria-pressed={verdict === v}
      aria-label={label}
      disabled={status === "saved"}
      onClick={() => setVerdict(v)}
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 text-[12px] rounded-[4px] border cursor-pointer ${
        verdict === v
          ? "border-[var(--text-main)] bg-[var(--bg-subtle)] text-[var(--text-main)]"
          : "border-[var(--border-hairline)] text-[var(--text-muted)] hover:bg-[var(--bg-subtle)]"
      }`}
    >
      <Icon className="h-3.5 w-3.5" />
      {label}
    </button>
  );

  return (
    <div
      data-testid="explain-feedback"
      className="mt-4 pt-3 pb-4 border-t border-[var(--border-hairline)] flex flex-col gap-2 text-[12px]"
    >
      <div className="flex items-center gap-2">
        <span className="text-[var(--text-muted)]">Was this explanation right?</span>
        {btn("up", "Right", ThumbsUp)}
        {btn("down", "Wrong", ThumbsDown)}
      </div>
      {verdict && status !== "saved" && (
        <div className="flex items-center gap-2">
          <input
            data-testid="feedback-note"
            value={note}
            maxLength={2000}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Optional note: what did you expect?"
            className="flex-1 px-2 py-1 text-[12px] rounded-[4px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-main)]"
          />
          <button
            type="button"
            data-testid="feedback-submit"
            disabled={status === "saving"}
            onClick={submit}
            className="px-2.5 py-1 text-[12px] rounded-[4px] border border-[var(--border-hairline)] cursor-pointer hover:bg-[var(--bg-subtle)]"
          >
            {status === "saving" ? "Saving…" : "Save"}
          </button>
        </div>
      )}
      {status === "saved" && (
        <span data-testid="feedback-saved" className="text-[var(--text-muted)]">
          Saved locally. Thank you.
        </span>
      )}
      {status === "error" && (
        <span data-testid="feedback-error" className="text-[var(--trend-down)]">
          Could not save feedback. Try again.
        </span>
      )}
    </div>
  );
}
