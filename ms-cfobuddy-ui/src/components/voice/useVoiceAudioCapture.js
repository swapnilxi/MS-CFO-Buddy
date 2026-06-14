import { useCallback, useRef } from "react";

export default function useVoiceAudioCapture(onPCMData, onSpeechStart, onSpeechEnded, onError) {
  const audioContextRef = useRef(null);
  const micStreamRef = useRef(null);
  const workletNodeRef = useRef(null);
  const onPCMDataRef = useRef(onPCMData);
  const onSpeechStartRef = useRef(onSpeechStart);
  const onSpeechEndedRef = useRef(onSpeechEnded);
  const onErrorRef = useRef(onError);

  onPCMDataRef.current = onPCMData;
  onSpeechStartRef.current = onSpeechStart;
  onSpeechEndedRef.current = onSpeechEnded;
  onErrorRef.current = onError;

  const startMicrophone = useCallback(async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error("HTTPS_REQUIRED");
      }

      const micStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: 16000,
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      micStreamRef.current = micStream;
      const audioContext = new AudioContext({ sampleRate: 16000 });
      audioContextRef.current = audioContext;

      const workletCode = `
        class PCMProcessor extends AudioWorkletProcessor {
          constructor() {
            super();
            this._bufferSize = 4096;
            this._buffer = new Float32Array(this._bufferSize);
            this._offset = 0;
            this._isSpeaking = false;
            this._silenceSamples = 0;
            this._silenceThreshold = 16000 * 1.5;
          }

          process(inputs) {
            const input = inputs[0];
            if (!input || !input[0]) return true;
            const channel = input[0];

            let sumSquares = 0;
            for (let i = 0; i < channel.length; i++) {
              sumSquares += channel[i] * channel[i];
            }
            const rms = Math.sqrt(sumSquares / channel.length);

            if (rms > 0.05) {
              this._silenceSamples = 0;
              if (!this._isSpeaking) {
                this._isSpeaking = true;
                this.port.postMessage({ type: 'speech_start' });
              }
            } else if (this._isSpeaking) {
              this._silenceSamples += channel.length;
              if (this._silenceSamples > this._silenceThreshold) {
                this._isSpeaking = false;
                this.port.postMessage({ type: 'speech_end' });
              }
            }

            for (let i = 0; i < channel.length; i++) {
              this._buffer[this._offset++] = channel[i];
              if (this._offset >= this._bufferSize) {
                const pcm = new Int16Array(this._bufferSize);
                for (let j = 0; j < this._bufferSize; j++) {
                  const sample = Math.max(-1, Math.min(1, this._buffer[j]));
                  pcm[j] = sample < 0 ? sample * 0x8000 : sample * 0x7FFF;
                }
                this.port.postMessage(pcm.buffer, [pcm.buffer]);
                this._buffer = new Float32Array(this._bufferSize);
                this._offset = 0;
              }
            }
            return true;
          }
        }
        registerProcessor('pcm-processor', PCMProcessor);
      `;

      const blob = new Blob([workletCode], { type: "application/javascript" });
      const workletUrl = URL.createObjectURL(blob);
      await audioContext.audioWorklet.addModule(workletUrl);
      URL.revokeObjectURL(workletUrl);

      const source = audioContext.createMediaStreamSource(micStream);
      const audioWorkletNode = new AudioWorkletNode(audioContext, "pcm-processor");
      workletNodeRef.current = audioWorkletNode;

      audioWorkletNode.port.onmessage = (event) => {
        if (event.data && event.data.type === "speech_start") {
          onSpeechStartRef.current?.();
          return;
        }
        if (event.data && event.data.type === "speech_end") {
          onSpeechEndedRef.current?.();
          return;
        }
        if (event.data instanceof ArrayBuffer) {
          onPCMDataRef.current?.(event.data);
        }
      };

      source.connect(audioWorkletNode);
      audioWorkletNode.connect(audioContext.destination);
      return true;
    } catch (error) {
      const err = error || {};
      if (err.message === "HTTPS_REQUIRED") {
        onErrorRef.current?.("Microphone access requires HTTPS. Voice features will not work over plain HTTP in deployed environments.");
      } else if (err.name === "NotAllowedError") {
        onErrorRef.current?.("Microphone access was blocked by the browser. Please allow microphone access and try again.");
      } else if (err.name === "NotFoundError") {
        onErrorRef.current?.("No microphone was found on this device.");
      } else {
        onErrorRef.current?.(`Microphone error: ${err.message || "unknown error"}`);
      }
      return false;
    }
  }, []);

  const stopMicrophone = useCallback(() => {
    if (workletNodeRef.current) {
      workletNodeRef.current.disconnect();
      workletNodeRef.current = null;
    }
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((track) => track.stop());
      micStreamRef.current = null;
    }
    if (audioContextRef.current && audioContextRef.current.state !== "closed") {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }
  }, []);

  return { startMicrophone, stopMicrophone };
}
