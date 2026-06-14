import { useCallback, useEffect, useRef, useState } from "react";

const VOICE_WS_URL = import.meta.env.VITE_VOICE_WS_URL || "ws://localhost:8000/ws";

export default function useVoiceWebSocket({ onState, onTranscript, onAudio, onError, onTurnEnd }) {
  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);
  const reconnectAttempts = useRef(0);
  const handlersRef = useRef({ onState, onTranscript, onAudio, onError, onTurnEnd });
  const [isConnected, setIsConnected] = useState(false);

  handlersRef.current = { onState, onTranscript, onAudio, onError, onTurnEnd };

  const connect = useCallback(() => {
    if (reconnectTimer.current) {
      clearTimeout(reconnectTimer.current);
      reconnectTimer.current = null;
    }

    reconnectAttempts.current = 0;

    const doConnect = () => {
      try {
        const ws = new WebSocket(VOICE_WS_URL);
        ws.binaryType = "arraybuffer";

        ws.onopen = () => {
          setIsConnected(true);
          reconnectAttempts.current = 0;
        };

        ws.onmessage = (event) => {
          if (event.data instanceof ArrayBuffer) {
            handlersRef.current.onAudio?.(event.data);
            return;
          }

          try {
            const message = JSON.parse(event.data);
            switch (message.type) {
              case "state":
                handlersRef.current.onState?.(message.value);
                break;
              case "transcript":
                handlersRef.current.onTranscript?.(message.role, message.text);
                break;
              case "error":
                handlersRef.current.onError?.(message.message);
                break;
              case "turn_end":
                handlersRef.current.onTurnEnd?.();
                break;
              default:
                break;
            }
          } catch (error) {
            handlersRef.current.onError?.(error instanceof Error ? error.message : "Voice message parse failed.");
          }
        };

        ws.onclose = () => {
          setIsConnected(false);
          reconnectAttempts.current += 1;

          if (reconnectAttempts.current <= 3) {
            const delay = Math.min(3000 * reconnectAttempts.current, 12000);
            reconnectTimer.current = setTimeout(doConnect, delay);
          } else {
            handlersRef.current.onError?.("Voice backend not running. Start the websocket server to enable voice.");
          }
        };

        ws.onerror = () => {
          // onclose handles retries
        };

        wsRef.current = ws;
      } catch (error) {
        handlersRef.current.onError?.(error instanceof Error ? error.message : "Failed to open voice websocket.");
      }
    };

    doConnect();
  }, []);

  const disconnect = useCallback(() => {
    if (reconnectTimer.current) {
      clearTimeout(reconnectTimer.current);
      reconnectTimer.current = null;
    }
    if (wsRef.current) {
      wsRef.current.onclose = null;
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnected(false);
  }, []);

  useEffect(() => () => disconnect(), [disconnect]);

  const sendJSON = useCallback((payload) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  }, []);

  const sendBinary = useCallback((buffer) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(buffer);
    }
  }, []);

  return { isConnected, connect, disconnect, sendJSON, sendBinary };
}
