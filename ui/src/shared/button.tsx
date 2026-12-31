import clsx from "clsx";
import { Check, LoaderCircle, type LucideIcon, Pause, Play, X } from "lucide-react";
import type { ComponentProps } from "react";

import { useOutcome } from "./clipboard.ts";

const VARIANTS = {
  primary: "bg-primary text-primary-foreground hover:bg-primary-hover",
  outline: "border-control-border bg-field hover:border-control-border-hover hover:bg-field-hover",
  ghost: "text-muted-foreground hover:bg-field-hover hover:text-foreground",
};

type ButtonProps = ComponentProps<"button"> & {
  variant?: keyof typeof VARIANTS;
  size?: "default" | "sm";
};

export function Button({
  variant = "primary",
  size = "default",
  className,
  ...props
}: ButtonProps) {
  return (
    <button
      type="button"
      className={clsx(
        "inline-flex shrink-0 items-center justify-center gap-1.5 rounded-full border border-transparent whitespace-nowrap transition-colors select-none disabled:pointer-events-none disabled:opacity-50",
        size === "sm" ? "h-8 px-3 text-[13px]" : "h-9 px-3.5",
        VARIANTS[variant],
        className,
      )}
      {...props}
    />
  );
}

type ActionButtonProps = {
  icon: LucideIcon;
  label: string;
  /** Returns whether it worked, which the button then shows. */
  action: () => Promise<boolean>;
};

/** An icon button that confirms its action, such as a copy, in place. */
export function ActionButton({ icon: Icon, label, action }: ActionButtonProps) {
  const [outcome, report] = useOutcome();
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={async () => report(await action())}
      className="grid size-8 shrink-0 place-items-center rounded-lg text-muted-foreground transition-colors hover:bg-field-hover hover:text-foreground [&_svg]:size-4"
    >
      {outcome === "done" && <Check className="text-success" />}
      {outcome === "failed" && <X className="text-destructive" />}
      {!outcome && <Icon />}
      <span role="status" className="sr-only">
        {outcome === "done" && "Done"}
        {outcome === "failed" && "That didn’t work"}
      </span>
    </button>
  );
}

type PlayButtonProps = {
  state: "idle" | "loading" | "playing";
  disabled?: boolean;
  size?: "default" | "lg";
  onClick: () => void;
};

export function PlayButton({ state, disabled, size = "default", onClick }: PlayButtonProps) {
  const label = { idle: "Play", loading: "Loading", playing: "Pause" }[state];
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className={clsx(
        "grid shrink-0 place-items-center rounded-full transition-colors disabled:opacity-50",
        size === "lg" ? "size-14 [&_svg]:size-5" : "size-10 [&_svg]:size-4",
        state === "playing"
          ? "bg-play-active text-play-active-foreground hover:bg-play-active-hover"
          : "bg-play-idle text-play-idle-foreground enabled:hover:bg-play-idle-hover",
      )}
    >
      {state === "loading" && <LoaderCircle className="animate-spin" />}
      {state === "playing" && <Pause fill="currentColor" strokeWidth={0} />}
      {state === "idle" && <Play fill="currentColor" className="translate-x-px" />}
    </button>
  );
}
