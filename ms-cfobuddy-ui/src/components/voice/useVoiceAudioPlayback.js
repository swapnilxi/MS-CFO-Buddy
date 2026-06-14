import { useCallback, useRef } from "react";

export default function useVoiceAudioPlayback() {
  const playbackContextRef = useRef(null);
  const workletNodeRef = useRef(null);
  const workletReadyRef = useRef(false);
  const initPromiseRef = useRef(null);
  const pendingChunksRef = useRef([]);
  const prebufferSamplesRef = useRef(0);

  const PREBUFFER_SECONDS = 0.05;

  const setupWorklet = useCallback(async () => {
    const ctx = new AudioContext({ sampleRate: 24000 });
    playbackContextRef.current = ctx;
    prebufferSamplesRef.current = Math.floor(ctx.sampleRate * PREBUFFER_SECONDS);

    if (ctx.state === "suspended") {
      await ctx.resume();
    }

    const workletCode = `
      class PlaybackProcessor extends AudioWorkletProcessor {
        constructor() {
          super();
          this._chunks = [];
          this._current = null;
          this._offset = 0;
          this._queuedSamples = 0;
          this._isPrimed = false;
          this._prebufferSamples = 1200;
          this._maxPrebufferSamples = 7200;

          this.port.onmessage = (event) => {
            if (event.data === null) {
              this._chunks = [];
              this._current = null;
              this._offset = 0;
              this._queuedSamples = 0;
              this._isPrimed = false;
              return;
            }
            if (event.data && event.data.type === 'config') {
              if (Number.isFinite(event.data.prebufferSamples)) {
                this._prebufferSamples = Math.max(0, event.data.prebufferSamples | 0);
                this._maxPrebufferSamples = Math.max(this._prebufferSamples, this._maxPrebufferSamples);
              }
              return;
            }
            this._chunks.push(event.data);
            this._queuedSamples += event.data.length;
          };
        }

        process(inputs, outputs) {
          const out = outputs[0][0];
          let i = 0;

          if (!this._isPrimed) {
            if (this._queuedSamples < this._prebufferSamples) {
              while (i < out.length) out[i++] = 0;
              return true;
            }
            this._isPrimed = true;
          }

          while (i < out.length) {
            if (!this._current || this._offset >= this._current.length) {
              if (this._chunks.length === 0) {
                while (i < out.length) out[i++] = 0;
                this._current = null;
                this._prebufferSamples = Math.min(this._prebufferSamples + 240, this._maxPrebufferSamples);
                this._isPrimed = false;
                return true;
              }
              this._current = this._chunks.shift();
              this._offset = 0;
            }

            const available = this._current.length - this._offset;
            const need = out.length - i;
            const n = Math.min(available, need);

            out.set(this._current.subarray(this._offset, this._offset + n), i);
            this._offset += n;
            i += n;
            this._queuedSamples -= n;
          }

          return true;
        }
      }
      registerProcessor('playback-processor', PlaybackProcessor);
    `;

    const blob = new Blob([workletCode], { type: "application/javascript" });
    const url = URL.createObjectURL(blob);
    await ctx.audioWorklet.addModule(url);
    URL.revokeObjectURL(url);

    const node = new AudioWorkletNode(ctx, "playback-processor");
    node.port.postMessage({ type: "config", prebufferSamples: prebufferSamplesRef.current });
    node.connect(ctx.destination);
    workletNodeRef.current = node;
    workletReadyRef.current = true;
  }, []);

  const handleAudioResponse = useCallback((arrayBuffer) => {
    const byteLength = arrayBuffer.byteLength;
    const safeLength = byteLength - (byteLength % 2);
    if (safeLength === 0) return;
    const safeBuffer = byteLength === safeLength ? arrayBuffer : arrayBuffer.slice(0, safeLength);
    const int16 = new Int16Array(safeBuffer);
    const float32 = new Float32Array(int16.length);

    for (let i = 0; i < int16.length; i += 1) {
      float32[i] = int16[i] / 32768.0;
    }

    if (workletReadyRef.current && workletNodeRef.current) {
      workletNodeRef.current.port.postMessage(float32, [float32.buffer]);
      return;
    }

    pendingChunksRef.current.push(float32);

    if (!initPromiseRef.current) {
      initPromiseRef.current = setupWorklet().then(() => {
        for (const chunk of pendingChunksRef.current) {
          workletNodeRef.current.port.postMessage(chunk, [chunk.buffer]);
        }
        pendingChunksRef.current = [];
      });
    }
  }, [setupWorklet]);

  const initPlayback = useCallback(() => {
    if (!initPromiseRef.current) {
      initPromiseRef.current = setupWorklet().then(() => {
        for (const chunk of pendingChunksRef.current) {
          workletNodeRef.current.port.postMessage(chunk, [chunk.buffer]);
        }
        pendingChunksRef.current = [];
      });
    }
  }, [setupWorklet]);

  const stopPlayback = useCallback(() => {
    if (workletNodeRef.current) {
      try {
        workletNodeRef.current.port.postMessage(null);
      } catch {
        // ignore
      }
      workletNodeRef.current.disconnect();
      workletNodeRef.current = null;
    }
    if (playbackContextRef.current && playbackContextRef.current.state !== "closed") {
      playbackContextRef.current.close();
      playbackContextRef.current = null;
    }
    workletReadyRef.current = false;
    initPromiseRef.current = null;
    pendingChunksRef.current = [];
  }, []);

  return { initPlayback, handleAudioResponse, stopPlayback };
}
