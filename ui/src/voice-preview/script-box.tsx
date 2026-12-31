import clsx from "clsx";
import { type RefObject, useMemo, useRef, useState } from "react";

import { useAnimationFrame } from "../shared/audio.ts";
import type { Line } from "./clips.ts";
import type { Player } from "./player.ts";
import { type Stamp, spokenIndex, timeWords } from "./words.ts";

const MAX_LENGTH = 500;
/** The same box for both views, so the text doesn't move when playback starts. */
const TEXT = "block max-h-36 min-h-18 w-full overflow-y-auto text-base leading-6 [scrollbar-width:none]";

type ReadAlongProps = { player: Player; line: Line; stamps: Stamp[] };

/** The line while it is spoken, with the current word marked. Clicking a word jumps to it. */
function ReadAlong({ player, line, stamps }: ReadAlongProps) {
  const box = useRef<HTMLDivElement>(null);
  const [spoken, setSpoken] = useState(-1);
  const tokens = useMemo(
    () => timeWords(line.text, stamps, player.duration(), line.language),
    [player, line.text, line.language, stamps],
  );

  useAnimationFrame(true, () => {
    const next = spokenIndex(tokens, player.time());
    if (next === spoken) return;
    setSpoken(next);
    // `scrollIntoView` would also scroll the chat around the card.
    const word = box.current?.children[next];
    if (!box.current || !(word instanceof HTMLElement)) return;
    box.current.scrollTo({ top: word.offsetTop - box.current.clientHeight / 3, behavior: "smooth" });
  });

  return (
    <div
      ref={box}
      lang={line.language}
      dir="auto"
      className={clsx(TEXT, "relative wrap-break-word whitespace-pre-wrap")}
    >
      {tokens.map((token, i) => (
        <span
          // Tokens never move, so their position identifies them.
          key={i}
          onClick={() => {
            if (token.isWord) player.seek(token.start);
          }}
          className={clsx(
            "rounded-sm transition-colors",
            token.isWord && "cursor-pointer hover:bg-field-hover",
            i > spoken && "text-placeholder",
            i === spoken && "bg-play-idle text-play-idle-foreground",
          )}
        >
          {token.text}
        </span>
      ))}
    </div>
  );
}

type ScriptBoxProps = {
  player: Player;
  line: Line;
  /** Word timing while the line is being spoken. */
  stamps: Stamp[] | undefined;
  editor: RefObject<HTMLTextAreaElement | null>;
  onChange: (text: string) => void;
  onPlay: () => void;
};

/** What the voice says: editable, and followed word by word during playback. */
export function ScriptBox({ player, line, stamps, editor, onChange, onPlay }: ScriptBoxProps) {
  if (stamps) return <ReadAlong player={player} line={line} stamps={stamps} />;
  return (
    <textarea
      ref={editor}
      aria-label="What the voice says"
      placeholder="Type something for this voice to say"
      lang={line.language}
      dir="auto"
      maxLength={MAX_LENGTH}
      value={line.text}
      onChange={(event) => onChange(event.target.value)}
      onKeyDown={(event) => {
        if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey)) return;
        event.preventDefault();
        onPlay();
      }}
      className={clsx(TEXT, "field-sizing-content resize-none outline-none placeholder:text-placeholder")}
    />
  );
}
