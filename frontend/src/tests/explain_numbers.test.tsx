/* eslint-disable @typescript-eslint/no-explicit-any */
import React from "react";
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { ExplainDialog, type ExplainCompletedPayload } from "@/components/dashboard/ExplainDialog";
import fixtures from "../../scripts/fixtures/explain_evidence.json";

vi.mock("react-chartjs-2", () => ({
  Bar: () => <div data-testid="mock-bar" />,
  Line: () => <div data-testid="mock-line" />,
}));

function evidenceNumbers(node: unknown, out: Set<number>) {
  if (typeof node === "number" && Number.isFinite(node)) {
    out.add(node);
  } else if (typeof node === "string") {
    for (const m of node.matchAll(/-?\d[\d,]*\.?\d*/g)) {
      const v = Number(m[0].replace(/,/g, ""));
      if (Number.isFinite(v)) out.add(v);
    }
  } else if (Array.isArray(node)) {
    node.forEach((n) => evidenceNumbers(n, out));
  } else if (node && typeof node === "object") {
    Object.values(node as object).forEach((n) => evidenceNumbers(n, out));
  }
}

function decimals(token: string): number {
  const m = token.match(/\.(\d+)/);
  return m ? m[1].length : 0;
}

/** A rendered figure is grounded if some Evidence number rounds to it at the DISPLAYED precision
 *  (also as a percentage x100, and in thousands/millions for k/M figures). */
function grounded(token: string, suffix: string, nums: Set<number>): boolean {
  const d = decimals(token);
  const shown = Math.abs(Number(token.replace(/,/g, "")));
  const scale = suffix === "k" ? 1e3 : suffix === "M" ? 1e6 : 1;
  const r = (x: number) => Number((Math.abs(x) / scale).toFixed(d));
  for (const e of nums) {
    for (const cand of [e, e * 100, e / 100]) {
      if (r(cand) === shown) return true;
    }
  }
  return false;
}

function ungroundedNumbers(evidence: any, headline: string): string[] {
  const payload = {
    evidence,
    narrative: { headline, supporting_sentences: ["Fixture sentence."], caveats: [] },
  } as unknown as ExplainCompletedPayload;
  render(
    <ExplainDialog
      isOpen
      onClose={() => {}}
      dashboardId="d"
      chartId="c"
      baselineMode="previous_period"
      onBaselineModeChange={() => {}}
      initialCompletedData={payload}
    />
  );
  const parts: string[] = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) parts.push(walker.currentNode.textContent || "");
  const text = parts.join(" ").replace(/\d{4}-\d{2}-\d{2}/g, " ");
  const nums = new Set<number>();
  evidenceNumbers(evidence, nums);
  [0, 1, 2, 3, 4, 5, 10, 15, 100].forEach((n) => nums.add(n));
  return [...text.matchAll(/(\d[\d,]*\.?\d*)\s?(k|M)?/g)]
    .filter((m) => !grounded(m[1], m[2] || "", nums))
    .map((m) => m[0]);
}

describe("negative control", () => {
  it("flags a number that is not in the Evidence", () => {
    expect((ungroundedNumbers((fixtures as any).high, "Revenue fell $987,654")).map((s) => s.trim())).toContain("987,654");
  });
});

describe("Explain dialog renders only numbers that exist in its Evidence", () => {
  for (const level of ["high", "low"] as const) {
    it(`fixture: ${level} confidence`, () => {
      const evidence = (fixtures as any)[level];
      const payload = {
        evidence,
        narrative: { headline: "Fixture", supporting_sentences: ["Fixture sentence."], caveats: [] },
      } as unknown as ExplainCompletedPayload;
      render(
        <ExplainDialog
          isOpen
          onClose={() => {}}
          dashboardId="d"
          chartId="c"
          baselineMode="previous_period"
          onBaselineModeChange={() => {}}
          initialCompletedData={payload}
        />
      );
      const chunks: string[] = [];
      for (const tab of ["Summary", "Evidence", "Data checks"]) {
        fireEvent.click(screen.getByText(tab));
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const parts: string[] = [];
        while (walker.nextNode()) parts.push(walker.currentNode.textContent || "");
        chunks.push(parts.join(" "));
      }
      const text = chunks.join(" ").replace(/\d{4}-\d{2}-\d{2}/g, " ").replace(/\b\d{1,2} (Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b/g, " ");
      const nums = new Set<number>();
      evidenceNumbers(evidence, nums);
      [0, 1, 2, 3, 4, 5, 10, 15, 100].forEach((n) => nums.add(n)); // counts of items, labels
      const bad: string[] = [];
      for (const m of text.matchAll(/(\d[\d,]*\.?\d*)\s?(k|M)?/g)) {
        const token = m[1];
        if (!grounded(token, m[2] || "", nums)) bad.push(m[0]);
      }
      expect(bad).toEqual([]);
    });
  }
});
