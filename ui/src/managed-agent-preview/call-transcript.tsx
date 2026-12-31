import { ChevronDown } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "../shared/button.tsx";
import { type Role, responseLatency } from "./transcript.ts";
import { TurnView } from "./turn-view.tsx";
import type { CallRecord } from "./use-call.ts";

const END_THRESHOLD_PX = 24;

/** Keeps the newest turn in view until the user scrolls up, and again once they return to the end. */
function useFollow(callCount: number) {
  const viewport = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  const lastTop = useRef(0);
  const [isFollowing, setIsFollowing] = useState(true);

  const follow = useCallback((next: boolean) => {
    following.current = next;
    setIsFollowing(next);
  }, []);
  const toEnd = useCallback(() => {
    if (!viewport.current || !following.current) return;
    viewport.current.scrollTop = viewport.current.scrollHeight;
    lastTop.current = viewport.current.scrollTop;
  }, []);

  useEffect(() => {
    if (!content.current) return;
    const observer = new ResizeObserver(toEnd);
    observer.observe(content.current);
    return () => observer.disconnect();
  }, [toEnd]);
  // A new call starts at the end, wherever the user had scrolled to.
  useEffect(() => {
    if (callCount === 0) return;
    follow(true);
    toEnd();
  }, [callCount, follow, toEnd]);

  function onScroll() {
    if (!viewport.current) return;
    const { scrollHeight, scrollTop, clientHeight } = viewport.current;
    const left = scrollHeight - scrollTop - clientHeight;
    // Shrinking content also moves the view up, but leaves it at the end.
    if (left <= 1) follow(true);
    else if (scrollTop < lastTop.current) follow(false);
    else if (scrollTop > lastTop.current && left < END_THRESHOLD_PX) follow(true);
    lastTop.current = scrollTop;
  }
  const jump = () =>
    viewport.current?.scrollTo({ top: viewport.current.scrollHeight, behavior: "smooth" });
  return { viewport, content, isFollowing, onScroll, jump };
}

type CallTranscriptProps = {
  calls: CallRecord[];
  agentName: string;
  readVoice: (role: Role) => number;
};

export function CallTranscript({ calls, agentName, readVoice }: CallTranscriptProps) {
  const { viewport, content, isFollowing, onScroll, jump } = useFollow(calls.length);
  return (
    <div className="relative h-64 overflow-hidden border-t border-boundary">
      <div
        ref={viewport}
        tabIndex={0}
        role="log"
        aria-live="polite"
        aria-label="Live call transcript"
        onScroll={onScroll}
        // Anchoring would hold the caret in place, dragging the view down as text arrives.
        className="h-full overflow-y-auto overscroll-contain -outline-offset-2 [overflow-anchor:none]"
      >
        <div ref={content} className="flex min-h-full flex-col gap-2 px-4 py-3">
          {calls.map((call, i) => {
            const isLast = i === calls.length - 1;
            return (
              <div key={call.id} className="contents">
                {call.turns.map((turn, j) => (
                  <TurnView
                    key={turn.id}
                    turn={turn}
                    agentName={agentName}
                    latency={responseLatency(turn, call.turns[j - 1])}
                    readVoice={readVoice}
                  />
                ))}
                {isLast && call.ended && call.turns.length === 0 && (
                  <p className="m-auto py-6 text-muted-foreground">
                    This call ended before anyone spoke.
                  </p>
                )}
                {!isLast && call.length && (
                  <p className="flex items-center gap-2.5 py-1 text-xs text-muted-foreground before:h-px before:flex-1 before:bg-boundary after:h-px after:flex-1 after:bg-boundary">
                    Call ended · {call.length}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </div>
      <Button
        variant="outline"
        size="sm"
        inert={isFollowing}
        onClick={jump}
        className="absolute bottom-3 left-1/2 -translate-x-1/2 transition-[translate,opacity] duration-200 inert:translate-y-full inert:opacity-0"
      >
        <ChevronDown aria-hidden="true" className="size-3.5" />
        Latest
      </Button>
    </div>
  );
}
