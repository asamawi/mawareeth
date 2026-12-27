"use client";

import { useId, useState } from "react";

import { focusRing } from "../ui";

export type CopyText = { copy: string; copyName: string; copied: string; copyFailed: string };

/** A named block of code with a copy button. The code stays left to right and scrolls inside itself. */
export function CodeBlock({ title, code, text }: { title: string; code: string; text: CopyText }) {
  const titleId = useId();
  const [outcome, setOutcome] = useState<"copied" | "failed" | null>(null);

  async function copy() {
    setOutcome(null); // emptied first, so that a second copy is announced too
    try {
      await navigator.clipboard.writeText(code);
      setOutcome("copied");
    } catch {
      setOutcome("failed");
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 id={titleId} className="font-semibold">{title}</h3>
        <button
          type="button"
          aria-label={text.copyName.replace("{name}", title)}
          onClick={() => void copy()}
          className={`inline-flex min-h-11 cursor-pointer items-center rounded-lg border border-line px-4 text-sm font-semibold hover:bg-surface ${focusRing}`}
        >
          {text.copy}
        </button>
      </div>
      <pre
        dir="ltr"
        translate="no"
        tabIndex={0}
        role="region"
        aria-labelledby={titleId}
        className={`overflow-x-auto rounded-lg border border-line bg-surface p-4 text-start text-sm ${focusRing}`}
      >
        <code>{code}</code>
      </pre>
      <p role="status" className="text-sm empty:sr-only">
        {outcome === "copied" ? text.copied : outcome === "failed" ? text.copyFailed : null}
      </p>
    </div>
  );
}
