import workletSource from "./mic-worklet.js?raw";
import type { TurnEvent } from "./transcript.ts";

const SAMPLE_RATE = 44100;
// A small lead absorbs brief network stalls.
const PLAYBACK_LEAD_SECONDS = 0.1;

function toBase64(pcm16: Int16Array) {
  let binary = "";
  for (const byte of new Uint8Array(pcm16.buffer)) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary);
}

function fromBase64(base64: string) {
  return new Int16Array(Uint8Array.from(atob(base64), (char) => char.charCodeAt(0)).buffer);
}

function readRms(pcm16: Int16Array) {
  return Math.sqrt(pcm16.reduce((sum, sample) => sum + sample * sample, 0) / pcm16.length) / 32768;
}

type ServerMessage =
  | TurnEvent
  | { type: "session_ready" | "audio_output_clear" }
  | { type: "audio_output"; audio: string }
  | { type: "client_tool_call"; tool_call_id: string; expects_response?: boolean }
  | { type: "error"; fatal?: boolean; message: string };

type AgentCallOptions = {
  createSession: () => Promise<string>;
  onOpen: () => void;
  onReady: () => void;
  onTurnEvent: (event: TurnEvent) => void;
  onMicError: (error: unknown) => void;
  onEnd: (error?: Error) => void;
};
export type AgentCall = ReturnType<typeof startAgentCall>;

/**
 * Starts a browser call to the WebSocket URL `createSession` returns. `onMicError` or `onEnd`
 * runs once. If the call failed, `onEnd` gets an error whose message, if any, says why.
 */
export function startAgentCall({
  createSession,
  onOpen,
  onReady,
  onTurnEvent,
  onMicError,
  onEnd,
}: AgentCallOptions) {
  // Only runs once the user has clicked in the card; before that the browser suspends it.
  const context = new AudioContext({ sampleRate: SAMPLE_RATE });
  // Taps what is audible, since audio can arrive well before it plays.
  const output = context.createAnalyser();
  output.fftSize = 1024;
  output.connect(context.destination);
  const playing = new Set<AudioBufferSourceNode>();
  let playUntil = 0;
  let mic: MediaStream | undefined;
  let micLevel = 0;
  let muted = false;
  let hasWorklet = true;
  let socket: WebSocket | undefined;
  let ended = false;

  /** Releases the microphone and connection. Returns whether the call was still going. */
  function close() {
    if (ended) return false;
    ended = true;
    for (const track of mic?.getTracks() ?? []) track.stop();
    socket?.close(1000);
    void context.close();
    return true;
  }

  function end(error?: Error) {
    if (close()) onEnd(error);
  }

  function play(pcm16: Int16Array) {
    const buffer = context.createBuffer(1, pcm16.length, SAMPLE_RATE);
    buffer.copyToChannel(
      Float32Array.from(pcm16, (sample) => sample / 32768),
      0,
    );
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(output);
    source.onended = () => playing.delete(source);
    playing.add(source);
    if (playUntil < context.currentTime) playUntil = context.currentTime + PLAYBACK_LEAD_SECONDS;
    source.start(playUntil);
    playUntil += buffer.duration;
  }

  function stopPlayback() {
    for (const source of playing) source.stop();
    playUntil = 0;
  }

  function applyMute() {
    // A disabled track sends silence, which the agent still needs to receive.
    for (const track of mic?.getAudioTracks() ?? []) track.enabled = !muted;
  }

  function sendChunk(pcm16: Int16Array) {
    micLevel += (readRms(pcm16) - micLevel) * 0.16;
    if (socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({ type: "audio_input", audio: toBase64(pcm16) }));
  }

  function sendMic() {
    if (!mic) return;
    const source = context.createMediaStreamSource(mic);
    if (hasWorklet) {
      const processor = new AudioWorkletNode(context, "mic-processor");
      processor.port.onmessage = ({ data }) => sendChunk(data);
      source.connect(processor);
      return;
    }
    const processor = context.createScriptProcessor(2048, 1, 1);
    processor.onaudioprocess = ({ inputBuffer }) => {
      const samples = inputBuffer.getChannelData(0);
      sendChunk(Int16Array.from(samples, (sample) => Math.max(-1, Math.min(1, sample)) * 32767));
    };
    source.connect(processor);
    // It only runs while connected, and plays silence.
    processor.connect(context.destination);
  }

  /** Without an answer, the agent waits for the tool to time out. */
  function refuseClientTool(toolCallId: string) {
    socket?.send(
      JSON.stringify({
        type: "client_tool_result",
        tool_call_id: toolCallId,
        result: "Client tools aren't available in this preview.",
        is_error: true,
      }),
    );
  }

  function handleMessage(message: ServerMessage) {
    switch (message.type) {
      case "session_ready":
        sendMic();
        onReady();
        return;
      case "audio_output":
        play(fromBase64(message.audio));
        return;
      case "audio_output_clear":
        stopPlayback();
        return;
      case "turn_started":
      case "turn_output_text_delta":
      case "turn_ended":
        onTurnEvent(message);
        return;
      case "client_tool_call":
        if (message.expects_response) refuseClientTool(message.tool_call_id);
        return;
      case "error":
        if (message.fatal) end(new Error(message.message));
    }
  }

  async function connect() {
    try {
      mic = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch (error) {
      if (close()) onMicError(error);
      return;
    }
    if (ended) {
      for (const track of mic.getTracks()) track.stop();
      return;
    }
    for (const track of mic.getTracks()) {
      track.addEventListener("ended", () => end(new Error("Your microphone disconnected.")));
    }
    applyMute();
    const workletUrl = URL.createObjectURL(new Blob([workletSource], { type: "text/javascript" }));
    // Some hosts, such as Antigravity, block the blob: script AudioWorklet needs.
    // ScriptProcessorNode is deprecated but needs no script, so it's the fallback.
    await context.audioWorklet.addModule(workletUrl).catch(() => {
      hasWorklet = false;
    });
    URL.revokeObjectURL(workletUrl);

    const url = await createSession();
    if (ended) return;
    socket = new WebSocket(url);
    socket.onopen = () => {
      onOpen();
      socket?.send(
        JSON.stringify({
          type: "session_create",
          audio: {
            input_format: `pcm_${SAMPLE_RATE}`,
            // The only delivery that also works for agents with background sound.
            output_delivery: "speaking_pace",
            continuous_input: true,
          },
        }),
      );
    };
    socket.onmessage = ({ data }) => {
      if (ended) return;
      try {
        handleMessage(JSON.parse(data));
      } catch (error) {
        end(error as Error);
      }
    };
    socket.onclose = ({ code, reason }) => {
      if (code === 1000 || code === 1005) {
        // Let the agent's last words finish playing.
        setTimeout(() => end(), Math.max(0, playUntil - context.currentTime) * 1000);
        return;
      }
      // 1008 is the API rejecting the agent's configuration.
      if (code === 1008) end(new Error(reason));
      else end(new Error());
    };
  }

  connect().catch(end);

  return {
    end: () => end(),
    setMuted(next: boolean) {
      muted = next;
      applyMute();
    },
    output,
    getMicLevel: () => micLevel,
  };
}
