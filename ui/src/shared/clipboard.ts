import { useEffect, useState } from "react";

export async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Some sandboxes block the clipboard API but still allow a copy during a click.
    const field = document.createElement("textarea");
    field.value = text;
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.append(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    return copied;
  }
}

export type Outcome = "done" | "failed" | undefined;

/** The outcome of the last action, cleared after a moment so a button can confirm it. */
export function useOutcome(): [Outcome, (succeeded: boolean) => void] {
  const [outcome, setOutcome] = useState<{ value: Outcome }>({ value: undefined });
  useEffect(() => {
    if (!outcome.value) return;
    const timer = setTimeout(() => setOutcome({ value: undefined }), 1600);
    return () => clearTimeout(timer);
  }, [outcome]);
  return [outcome.value, (succeeded) => setOutcome({ value: succeeded ? "done" : "failed" })];
}
