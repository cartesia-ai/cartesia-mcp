/**
 * Plays decoded clips with Web Audio. An `<audio>` element would need the chat app
 * to allow `data:` media, which not all do, and a click right before it starts.
 */
export type Player = ReturnType<typeof createPlayer>;

export function createPlayer(onChange: (playing: boolean) => void) {
  let context: AudioContext | undefined;
  let clip: AudioBuffer | undefined;
  let source: AudioBufferSourceNode | undefined;
  /** Where in the clip playback last started, and when that was. */
  let from = 0;
  let startedAt = 0;

  const time = () => {
    if (!source || !context) return from;
    return Math.min(from + context.currentTime - startedAt, clip?.duration ?? 0);
  };

  function halt() {
    if (!source) return;
    from = time();
    source.onended = null;
    source.stop();
    source = undefined;
  }

  function start(at: number) {
    if (!context || !clip) return;
    halt();
    from = at;
    startedAt = context.currentTime;
    source = context.createBufferSource();
    source.buffer = clip;
    source.connect(context.destination);
    source.onended = () => {
      source = undefined;
      from = 0;
      onChange(false);
    };
    source.start(0, at);
    onChange(true);
  }

  return {
    time,
    duration: () => clip?.duration ?? 0,
    /** Call this during a click, or the browser won't let a clip start later. */
    unlock() {
      context ??= new AudioContext();
      void context.resume();
    },
    async load(bytes: ArrayBuffer) {
      halt();
      context ??= new AudioContext();
      clip = await context.decodeAudioData(bytes);
      from = 0;
    },
    resume: () => start(from),
    seek: (seconds: number) => start(seconds),
    pause() {
      halt();
      onChange(false);
    },
    close() {
      halt();
      void context?.close();
      context = undefined;
    },
  };
}
