// Runs in the AudioWorklet: batches mic samples into 16-bit PCM.
class MicProcessor extends AudioWorkletProcessor {
  buffer = new Int16Array(1024);
  length = 0;

  process([input]) {
    for (const sample of input[0] ?? []) {
      this.buffer[this.length++] = Math.max(-1, Math.min(1, sample)) * 32767;
      if (this.length === this.buffer.length) {
        this.port.postMessage(this.buffer.slice());
        this.length = 0;
      }
    }
    return true;
  }
}

registerProcessor("mic-processor", MicProcessor);
