import { useEffect, useRef, useState } from "react";

export function CopyButton({ value, label, className = "" }: { value: string; label: string; className?: string }) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  const resetTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(resetTimer.current), []);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setState("copied");
    } catch {
      setState("failed");
    }
    window.clearTimeout(resetTimer.current);
    resetTimer.current = window.setTimeout(() => setState("idle"), 2000);
  };

  return <button type="button" className={`copy-icon-button ${className}`} data-state={state} aria-label={state === "copied" ? "Copied" : state === "failed" ? "Copy failed" : label} onClick={() => void copy()}>
    {state === "copied" ? <svg viewBox="0 0 20 20" aria-hidden="true"><path d="m4.5 10.5 3.4 3.4 7.6-7.6" /></svg> : state === "failed" ? <svg viewBox="0 0 20 20" aria-hidden="true"><path d="m5 5 10 10M15 5 5 15" /></svg> : <svg viewBox="0 0 20 20" aria-hidden="true"><rect x="7" y="7" width="10" height="10" rx="1" /><path d="M13 5V4a1 1 0 0 0-1-1H4a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h1" /></svg>}
  </button>;
}
