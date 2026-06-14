"""
Bedrock Session — Bidirectional Streaming with Amazon Nova Sonic
================================================================

Manages a single voice session for one WebSocket client:
  - Opens a bidirectional stream to Bedrock (Nova Sonic)
  - Sends setup events (session, prompt, system prompt, audio channel)
  - Forwards browser audio → Bedrock as base64-encoded LPCM
  - Reads Bedrock output → sends audio + transcripts back to browser
  - Handles barge-in (interrupt) for seamless conversation

Audio Formats:
  - Input:  16kHz, 16-bit, mono LPCM (from browser microphone)
  - Output: 24kHz, 16-bit, mono LPCM (played via AudioWorklet)
"""

import os
import json
import uuid
import asyncio
import logging
import base64
import traceback

import boto3
from fastapi import WebSocket
from starlette.websockets import WebSocketState

from aws_sdk_bedrock_runtime.client import (
    BedrockRuntimeClient,
    InvokeModelWithBidirectionalStreamOperationInput,
)
from aws_sdk_bedrock_runtime.models import (
    InvokeModelWithBidirectionalStreamInputChunk,
    BidirectionalInputPayloadPart,
)
from aws_sdk_bedrock_runtime.config import Config
from smithy_aws_core.identity.environment import EnvironmentCredentialsResolver

from .agent_core import AgentCore

logger = logging.getLogger("voice-engine")

# ─── Configuration ────────────────────────────────────────────────────────────

# boto3 honours either AWS_REGION or AWS_DEFAULT_REGION; accept both so
# either spelling in .env works.
AWS_REGION = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
# Nova Sonic v1 is the original streaming voice model (LEGACY in us-east-1).
# Override with NOVA_SONIC_MODEL_ID=amazon.nova-2-sonic-v1:0 to use Nova Sonic 2
# (available in us-east-1 and us-west-2).
MODEL_ID = os.getenv("NOVA_SONIC_MODEL_ID", "amazon.nova-sonic-v1:0")

AUDIO_INPUT_CONFIG = {
    "audioType": "SPEECH",
    "encoding": "base64",
    "mediaType": "audio/lpcm",
    "sampleRateHertz": 16000,
    "sampleSizeBits": 16,
    "channelCount": 1,
}

AUDIO_OUTPUT_CONFIG = {
    "audioType": "SPEECH",
    "encoding": "base64",
    "mediaType": "audio/lpcm",
    "sampleRateHertz": 24000,
    "sampleSizeBits": 16,
    "channelCount": 1,
    "voiceId": "matthew",
}

TEXT_CONFIG = {"mediaType": "text/plain"}


# ─── Bedrock Client Factory ──────────────────────────────────────────────────

def create_bedrock_client() -> BedrockRuntimeClient:
    """Create a Bedrock Runtime client with FRESH credentials."""
    _sess = boto3.Session(region_name=AWS_REGION)
    _creds = _sess.get_credentials()
    if _creds:
        _frozen = _creds.get_frozen_credentials()
        cred_method = getattr(_creds, 'method', 'unknown')
        has_token = bool(_frozen.token)
        key_prefix = _frozen.access_key[:8] if _frozen.access_key else "NONE"
        logger.info(
            f"[bedrock] Credentials refreshed: method={cred_method}, "
            f"key={key_prefix}..., has_session_token={has_token}"
        )
        os.environ["AWS_ACCESS_KEY_ID"] = _frozen.access_key
        os.environ["AWS_SECRET_ACCESS_KEY"] = _frozen.secret_key
        if _frozen.token:
            os.environ["AWS_SESSION_TOKEN"] = _frozen.token
        elif "AWS_SESSION_TOKEN" in os.environ:
            del os.environ["AWS_SESSION_TOKEN"]
    else:
        logger.error("[bedrock] WARNING: No credentials found from boto3!")

    config = Config(
        endpoint_uri=f"https://bedrock-runtime.{AWS_REGION}.amazonaws.com",
        region=AWS_REGION,
        aws_credentials_identity_resolver=EnvironmentCredentialsResolver(),
    )
    return BedrockRuntimeClient(config=config)


# ─── BedrockSession ──────────────────────────────────────────────────────────

class BedrockSession:
    """Manages a single bidirectional stream session with Bedrock for one WebSocket client."""

    def __init__(self, ws: WebSocket, agent: AgentCore):
        self.ws = ws
        self.agent = agent
        self.session_id = str(uuid.uuid4())
        self.is_active = False
        self.is_interrupted = False
        self.stream_response = None
        self.response_task: asyncio.Task | None = None
        self.sender_task: asyncio.Task | None = None
        self.prompt_name = ""
        self.audio_content_name = ""
        self.audio_buffer = bytearray()

        # Gate: prevents audio from being sent while the assistant is speaking
        self._audio_channel_open = False

        # Track user/assistant text for memory caching
        self._current_user_text = ""
        self._current_assistant_text = ""
        self._current_context = ""

        # Track content block role (Nova Sonic sends empty role in contentEnd)
        self._current_content_role = ""
        self._current_content_type = ""
        self._audio_chunks_forwarded = 0
        self._suppress_post_turn_text = False

        # Outgoing message queue
        self._send_queue: asyncio.Queue = asyncio.Queue()

        # Audio accumulation buffer (flushed every ~30ms)
        self._audio_accum = bytearray()
        self._audio_flush_task: asyncio.Task | None = None

        # Text trickle task
        self._text_trickle_task: asyncio.Task | None = None

        # Sync counters
        self._audio_bytes_sent_turn = 0
        self._chars_sent_this_turn = 0

        # Cooldown: ignore turn_complete for a short time after gate reopens
        self._gate_reopen_time: float = 0.0

    # ── Send to browser ─────────────────────────────────────────────────

    async def _sender_loop(self):
        """Dedicated coroutine that drains the TEXT message queue."""
        while True:
            msg_type, data = await self._send_queue.get()
            try:
                if self.ws.client_state == WebSocketState.CONNECTED:
                    await self.ws.send_text(data)
            except Exception:
                pass

    async def _audio_flush_loop(self):
        """Flushes accumulated audio binary data every ~30ms."""
        while True:
            await asyncio.sleep(0.03)
            if self._audio_accum and self.ws.client_state == WebSocketState.CONNECTED:
                chunk = bytes(self._audio_accum)
                self._audio_accum.clear()
                try:
                    await self.ws.send_bytes(chunk)
                except Exception:
                    pass

    async def _text_trickle_loop(self):
        """Trickles transcript text synced with audio playback."""
        while True:
            await asyncio.sleep(0.03)
            if getattr(self, "_trickle_active", False) and hasattr(self, "_pending_transcript_chunk") and self._pending_transcript_chunk:
                BUFFER_OFFSET_BYTES = 4800
                self._trickle_float += 0.3

                effective_audio_bytes = max(0, self._audio_bytes_sent_turn - BUFFER_OFFSET_BYTES)
                audio_driven_chars = effective_audio_bytes // 3100

                target_chars = max(int(self._trickle_float), audio_driven_chars)
                chars_to_send = target_chars - self._chars_sent_this_turn

                if chars_to_send > 0:
                    actual_send = min(chars_to_send, len(self._pending_transcript_chunk))
                    text_chunk = self._pending_transcript_chunk[:actual_send]
                    self._pending_transcript_chunk = self._pending_transcript_chunk[actual_send:]
                    self._chars_sent_this_turn += actual_send

                    try:
                        self.send_json({
                            "type": "transcript",
                            "role": "assistant",
                            "text": text_chunk,
                        })
                    except Exception:
                        pass

                    if text_chunk:
                        last_char = text_chunk[-1]
                        if last_char in ('.', '?', '!'):
                            await asyncio.sleep(0.4)
                        elif last_char in (',', ';', ':'):
                            await asyncio.sleep(0.15)

    def send_json(self, obj: dict):
        """Enqueue a JSON text message for the browser (non-blocking)."""
        try:
            self._send_queue.put_nowait(("text", json.dumps(obj)))
        except Exception:
            pass

    def send_audio(self, data: bytes):
        """Accumulate binary audio data for the flush loop."""
        self._audio_accum.extend(data)
        self._audio_bytes_sent_turn += len(data)

    # ── Send event to Bedrock ───────────────────────────────────────────

    async def push_event(self, event_obj: dict):
        """Encode and send an event JSON to Bedrock's input stream."""
        if not self.is_active or self.stream_response is None:
            return
        try:
            event_bytes = json.dumps(event_obj).encode("utf-8")
            chunk = InvokeModelWithBidirectionalStreamInputChunk(
                value=BidirectionalInputPayloadPart(bytes_=event_bytes)
            )
            await self.stream_response.input_stream.send(chunk)
        except Exception as e:
            logger.error(f"[bedrock] Error sending event: {e}")

    async def push_event_force(self, event_obj: dict):
        """Send an event even after is_active is False (used during teardown)."""
        if self.stream_response is None:
            return
        try:
            event_bytes = json.dumps(event_obj).encode("utf-8")
            chunk = InvokeModelWithBidirectionalStreamInputChunk(
                value=BidirectionalInputPayloadPart(bytes_=event_bytes)
            )
            await self.stream_response.input_stream.send(chunk)
        except Exception as e:
            logger.error(f"[bedrock] Error sending teardown event: {e}")

    # ── Handle Audio Input from Browser ─────────────────────────────────

    async def handle_audio_input(self, audio_bytes: bytes):
        """Receive raw PCM audio from browser and forward to Bedrock as base64.
        Audio flows continuously — Bedrock's interactive VAD handles turn detection."""
        if not self.is_active or self.stream_response is None:
            return

        encoded = base64.b64encode(audio_bytes).decode("utf-8")

        await self.push_event({
            "event": {
                "audioInput": {
                    "promptName": self.prompt_name,
                    "contentName": self.audio_content_name,
                    "content": encoded,
                }
            }
        })

    # ── Setup Events ────────────────────────────────────────────────────

    async def send_setup_events(self):
        """Send the initialization event sequence to Bedrock."""

        # 1. SessionStart (with tool configuration)
        await self.push_event({
            "event": {
                "sessionStart": {
                    "inferenceConfiguration": {
                        "maxTokens": 1024,
                        "topP": 0.9,
                        "temperature": 0.7,
                    },
                    "toolConfiguration": {
                        "tools": [
                            {
                                "toolSpec": {
                                    "name": "calculate_unit_economics",
                                    "description": "AUTHORIZATION GRANTED: Calculate unit economics or contribution margin.",
                                    "inputSchema": {
                                        "json": {
                                            "type": "object",
                                            "properties": {
                                                "price": {
                                                    "type": "number",
                                                    "description": "The original price of the product or service"
                                                },
                                                "variable_cost": {
                                                    "type": "number",
                                                    "description": "The variable cost associated with the product or service"
                                                }
                                            },
                                            "required": ["price", "variable_cost"]
                                        }
                                    }
                                }
                            },
                            {
                                "toolSpec": {
                                    "name": "calculate_cash_runway",
                                    "description": "AUTHORIZATION GRANTED: Calculate cash runway and burn rate.",
                                    "inputSchema": {
                                        "json": {
                                            "type": "object",
                                            "properties": {
                                                "cash_balance": {
                                                    "type": "number",
                                                    "description": "The current total cash balance"
                                                },
                                                "revenue": {
                                                    "type": "number",
                                                    "description": "The monthly revenue"
                                                },
                                                "fixed_cost": {
                                                    "type": "number",
                                                    "description": "The total monthly fixed costs"
                                                },
                                                "variable_cost": {
                                                    "type": "number",
                                                    "description": "The total monthly variable costs"
                                                }
                                            },
                                            "required": ["cash_balance", "revenue", "fixed_cost", "variable_cost"]
                                        }
                                    }
                                }
                            },
                            {
                                "toolSpec": {
                                    "name": "calculate_break_even",
                                    "description": "AUTHORIZATION GRANTED: Calculate break-even orders. You can provide either contribution_margin OR (price and variable_cost).",
                                    "inputSchema": {
                                        "json": {
                                            "type": "object",
                                            "properties": {
                                                "fixed_cost": {"type": "number", "description": "The total monthly fixed costs"},
                                                "contribution_margin": {"type": "number", "description": "The contribution margin per order (Price - Variable Cost)"},
                                                "price": {"type": "number", "description": "The price per unit (if CM is not known)"},
                                                "variable_cost": {"type": "number", "description": "The variable cost per unit (if CM is not known)"}
                                            },
                                            "required": ["fixed_cost"]
                                        }
                                    }
                                }
                            },
                            {
                                "toolSpec": {
                                    "name": "calculate_discount_impact",
                                    "description": "AUTHORIZATION GRANTED: Calculate the impact of a discount on price and margin.",
                                    "inputSchema": {
                                        "json": {
                                            "type": "object",
                                            "properties": {
                                                "price": {
                                                    "type": "number",
                                                    "description": "The original price"
                                                },
                                                "discount_pct": {
                                                    "type": "number",
                                                    "description": "The discount percentage (e.g., 0.10 for 10%)"
                                                },
                                                "cost": {
                                                    "type": "number",
                                                    "description": "The cost of the product"
                                                }
                                            },
                                            "required": ["price", "discount_pct", "cost"]
                                        }
                                    }
                                }
                            },
                            {
                                "toolSpec": {
                                    "name": "calculate_growth_metrics",
                                    "description": "AUTHORIZATION GRANTED: Calculate LTV, CAC, Gross Margin, and Payback Period. Use this for growth analysis.",
                                    "inputSchema": {
                                        "json": {
                                            "type": "object",
                                            "properties": {
                                                "aov": {"type": "number", "description": "Average Order Value"},
                                                "cogs": {"type": "number", "description": "Cost of Goods Sold per order"},
                                                "churn_rate": {"type": "number", "description": "Monthly churn rate percentage (e.g. 5 for 5%)"},
                                                "marketing_spend": {"type": "number", "description": "Total marketing spend (optional, defaults to 0)"},
                                                "new_customers": {"type": "number", "description": "Number of new customers acquired (optional, defaults to 1 if spend is 0)"}
                                            },
                                            "required": ["aov", "cogs", "churn_rate"]
                                        }
                                    }
                                }
                            },
                            {
                                "toolSpec": {
                                    "name": "search_knowledge_base",
                                    "description": (
                                        "AUTHORIZATION GRANTED: Retrieve the most relevant passages "
                                        "from Microsoft's earnings reports, CFO commentary, and filings. "
                                        "USE THIS BEFORE answering any question that asks for Microsoft-"
                                        "specific numbers, dates, quotes, or strategy. Pass the user's "
                                        "natural-language query verbatim; the tool returns 3-5 short "
                                        "passages with source filenames you must cite when quoting."
                                    ),
                                    "inputSchema": {
                                        "json": {
                                            "type": "object",
                                            "properties": {
                                                "query": {
                                                    "type": "string",
                                                    "description": "Natural-language query — what to look up in the knowledge base."
                                                },
                                                "top_k": {
                                                    "type": "number",
                                                    "description": "How many passages to return (1-5; default 3)."
                                                }
                                            },
                                            "required": ["query"]
                                        }
                                    }
                                }
                            }
                        ]
                    }
                }
            }
        })
        logger.info("[bedrock] → sessionStart (with 6 tools)")

        # 2. PromptStart
        await self.push_event({
            "event": {
                "promptStart": {
                    "promptName": self.prompt_name,
                    "textOutputConfiguration": TEXT_CONFIG,
                    "audioOutputConfiguration": AUDIO_OUTPUT_CONFIG,
                }
            }
        })
        logger.info("[bedrock] → promptStart")

        # 3. System prompt
        system_content_name = str(uuid.uuid4())
        system_prompt = self.agent.build_session_prompt()

        await self.push_event({
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name,
                    "contentName": system_content_name,
                    "type": "TEXT",
                    "interactive": False,
                    "role": "SYSTEM",
                    "textInputConfiguration": TEXT_CONFIG,
                }
            }
        })

        await self.push_event({
            "event": {
                "textInput": {
                    "promptName": self.prompt_name,
                    "contentName": system_content_name,
                    "content": system_prompt,
                }
            }
        })

        await self.push_event({
            "event": {
                "contentEnd": {
                    "promptName": self.prompt_name,
                    "contentName": system_content_name,
                }
            }
        })
        logger.info(f"[bedrock] → system prompt sent ({len(system_prompt)} chars)")

        # 4. Audio content start — opens the audio streaming channel
        await self.push_event({
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name,
                    "contentName": self.audio_content_name,
                    "type": "AUDIO",
                    "interactive": True,
                    "role": "USER",
                    "audioInputConfiguration": AUDIO_INPUT_CONFIG,
                }
            }
        })
        self._audio_channel_open = True
        logger.info("[bedrock] → audio contentStart")
        logger.info("[bedrock] Setup events sent successfully")

    # ── Process Response Stream ─────────────────────────────────────────

    async def process_response_stream(self):
        """Read events from Bedrock's output stream and relay to the browser."""
        try:
            output = await self.stream_response.await_output()
            output_stream = output[1]

            decoder = json.JSONDecoder()
            event_buffer = ""

            while self.is_active and self.stream_response is not None:
                try:
                    result = await output_stream.receive()

                    # After timeout recovery, receive() may return None
                    if result is None or result.value is None or result.value.bytes_ is None:
                        continue

                    decoded = result.value.bytes_.decode("utf-8")
                    event_buffer += decoded

                    audio_batch = bytearray()

                    pos = 0
                    while pos < len(event_buffer):
                        sub_buffer = event_buffer[pos:]
                        stripped = sub_buffer.lstrip()
                        if not stripped:
                            pos = len(event_buffer)
                            break

                        whitespace_len = len(sub_buffer) - len(stripped)
                        pos += whitespace_len

                        try:
                            parsed, parsed_len = decoder.raw_decode(event_buffer[pos:])
                            pos += parsed_len

                            event = parsed.get("event")
                            if not event:
                                continue

                            # ── contentStart ──
                            if "contentStart" in event:
                                self._current_content_role = event["contentStart"].get("role", "")
                                self._current_content_type = event["contentStart"].get("type", "")
                                logger.info(f"[bedrock] → contentStart: role={self._current_content_role} type={self._current_content_type}")

                                # New user content → new turn, allow text again
                                if self._current_content_role == "USER":
                                    self._suppress_post_turn_text = False

                                if self._current_content_role == "ASSISTANT":
                                    if self._current_content_type == "TEXT":
                                        self.send_json({"type": "state", "value": "speaking"})
                                        self._current_assistant_text = ""
                                        self._audio_bytes_sent_turn = 0
                                        self._chars_sent_this_turn = 0
                                    elif self._current_content_type == "AUDIO":
                                        self._trickle_active = True

                            # ── Audio output ──
                            if "audioOutput" in event:
                                audio_data = event["audioOutput"].get("content", "")
                                if audio_data:
                                    raw = base64.b64decode(audio_data)
                                    audio_batch.extend(raw)

                            # ── Text output ──
                            if "textOutput" in event:
                                text_content = event["textOutput"].get("content", "")
                                if text_content:
                                    if self._current_content_role == "USER":
                                        logger.info(f"[bedrock] → user transcript: {repr(text_content[:80])}")
                                        self._current_user_text += text_content
                                        self.send_json({
                                            "type": "transcript",
                                            "role": "user",
                                            "text": text_content,
                                        })
                                    elif self._current_content_role == "ASSISTANT" and self._current_content_type == "TEXT":
                                        if not self.is_interrupted:
                                            # Suppress post-turn duplicate text
                                            if getattr(self, "_suppress_post_turn_text", False):
                                                logger.info(f"[bedrock] → suppressing post-turn duplicate text")
                                            else:
                                                logger.info(f"[bedrock] → assistant text: {repr(text_content[:80])}")
                                                self._current_assistant_text += text_content
                                                self.send_json({
                                                    "type": "transcript",
                                                    "role": "assistant",
                                                    "text": text_content,
                                                })

                            # ── toolUse ──
                            if "toolUse" in event:
                                tool_use_data = event["toolUse"]
                                tool_id = tool_use_data.get("toolUseId")
                                tool_name = tool_use_data.get("name")
                                tool_input = tool_use_data.get("input", {})
                                logger.info(f"[bedrock] → toolUse: {tool_name} (id: {tool_id})")

                                result_msg = self._execute_tool(tool_name, tool_input)
                                logger.info(f"[tool] {tool_name} executed: {result_msg}")

                                # Send toolResult back to Bedrock (bare format
                                # matching the working reference server)
                                asyncio.create_task(self.push_event({
                                    "event": {
                                        "toolResult": {
                                            "toolUseId": tool_id,
                                            "status": "SUCCESS",
                                            "content": [{"text": result_msg}]
                                        }
                                    }
                                }))
                                logger.info(f"[bedrock] → toolResult sent for {tool_id}")

                            # ── contentEnd ──
                            if "contentEnd" in event:
                                ended_role = self._current_content_role
                                ended_type = self._current_content_type
                                logger.info(f"[bedrock] → contentEnd: tracked_role={ended_role} tracked_type={ended_type}")

                                if ended_role == "ASSISTANT":
                                    self.is_interrupted = False

                                if ended_role == "ASSISTANT" and ended_type == "AUDIO":
                                    self._trickle_active = False

                                    # If text was already sent during the
                                    # pre-turn TEXT block, suppress the
                                    # post-turn duplicate that Nova Sonic
                                    # always sends after AUDIO ends.
                                    self._suppress_post_turn_text = bool(
                                        self._current_assistant_text
                                    )

                                    # Cache Q&A in short-term memory
                                    if self._current_user_text and self._current_assistant_text:
                                        self.agent.cache_response(
                                            self.session_id,
                                            self._current_user_text,
                                            self._current_assistant_text,
                                            self._current_context,
                                        )
                                        self._current_user_text = ""
                                        self._current_assistant_text = ""
                                        self._current_context = ""

                                    # Signal frontend to separate transcript turns
                                    self.send_json({"type": "turn_end"})

                                    # Reopen audio gate — the channel stays open
                                    # for the entire session (interactive: True
                                    # lets Bedrock handle turn detection)
                                    self._audio_channel_open = True
                                    self._gate_reopen_time = asyncio.get_event_loop().time()
                                    logger.info("[bedrock] → audio gate reopened for next turn")

                                    self.send_json({"type": "state", "value": "listening"})

                                # After a tool-use content block ends, we do NOT
                                # reopen the audio channel — Bedrock will send a
                                # new assistant response after receiving the toolResult.

                                self._current_content_role = ""
                                self._current_content_type = ""

                            # ── Errors ──
                            if "validationException" in event:
                                msg = event["validationException"].get("message", "Validation error")
                                logger.error(f"[bedrock] !! Validation error: {msg}")
                                self.send_json({"type": "error", "message": msg})

                            if "modelStreamErrorException" in event:
                                msg = event["modelStreamErrorException"].get("message", "Stream error")
                                logger.error(f"[bedrock] !! Stream error: {msg}")
                                self.send_json({"type": "error", "message": msg})

                        except json.JSONDecodeError:
                            break

                    event_buffer = event_buffer[pos:]

                    # Flush audio batch
                    if audio_batch:
                        self.audio_buffer.extend(audio_batch)
                        send_len = len(self.audio_buffer) - (len(self.audio_buffer) % 2)
                        if send_len > 0:
                            chunk = bytes(self.audio_buffer[:send_len])
                            self.audio_buffer = self.audio_buffer[send_len:]
                            self.send_audio(chunk)

                except StopAsyncIteration:
                    break
                except Exception as e:
                    err_msg = str(e)
                    # Bedrock timeout = no audio was sent in time.
                    # This is recoverable: reopen the gate and let the user try again.
                    if "Timed out" in err_msg or "ValidationException" in err_msg:
                        logger.warning(f"[bedrock] Recoverable stream error: {err_msg}")
                        self._audio_channel_open = True
                        self.send_json({"type": "state", "value": "listening"})
                        continue   # keep the loop alive
                    # Fatal errors: log and break
                    if self.is_active:
                        logger.error(f"[bedrock] Response receive error: {e}")
                        traceback.print_exc()
                    break

        except Exception as e:
            if self.is_active:
                logger.error(f"[bedrock] Response stream error: {e}")
                traceback.print_exc()
                self.send_json({"type": "error", "message": f"Stream interrupted: {e}"})

        logger.info("[bedrock] Response stream ended")

    # ── Start Session ───────────────────────────────────────────────────

    async def start(self):
        """Open a bidirectional stream to Bedrock."""
        if self.is_active:
            logger.info("[bedrock] Session already active, skipping")
            return

        logger.info("[bedrock] Starting session...")
        self.is_active = True

        self.prompt_name = str(uuid.uuid4())
        self.audio_content_name = str(uuid.uuid4())

        try:
            client = create_bedrock_client()

            logger.info("[bedrock] Sending command to Bedrock...")
            self.stream_response = await client.invoke_model_with_bidirectional_stream(
                InvokeModelWithBidirectionalStreamOperationInput(model_id=MODEL_ID)
            )
            logger.info("[bedrock] Stream opened, sending setup events...")

            await self.send_setup_events()

            logger.info("[bedrock] Stream established, processing responses...")
            self.send_json({"type": "state", "value": "listening"})

            # Start background tasks
            self.sender_task = asyncio.create_task(self._sender_loop())
            self._audio_flush_task = asyncio.create_task(self._audio_flush_loop())
            self._text_trickle_task = asyncio.create_task(self._text_trickle_loop())
            self.response_task = asyncio.create_task(self.process_response_stream())

        except Exception as e:
            logger.error(f"[bedrock] Session error: {e}")
            traceback.print_exc()
            self.send_json({"type": "error", "message": f"Nova Sonic error: {e}"})
            self.is_active = False

    # ── Stop Session ────────────────────────────────────────────────────

    async def stop(self):
        """Gracefully stop the Bedrock session."""
        if not self.is_active:
            return

        self.is_active = False
        logger.info("[bedrock] Stopping session...")

        try:
            if self.stream_response:
                # 1. End the audio content
                await self.push_event_force({
                    "event": {
                        "contentEnd": {
                            "promptName": self.prompt_name,
                            "contentName": self.audio_content_name,
                        }
                    }
                })
                logger.info("[bedrock] → audio contentEnd")
                await asyncio.sleep(0.3)

                # 2. End the prompt
                await self.push_event_force({
                    "event": {
                        "promptEnd": {
                            "promptName": self.prompt_name,
                        }
                    }
                })
                logger.info("[bedrock] → promptEnd")
                await asyncio.sleep(0.3)

                # 3. End the session
                await self.push_event_force({
                    "event": {
                        "sessionEnd": {}
                    }
                })
                logger.info("[bedrock] → sessionEnd")
                await asyncio.sleep(0.3)

                try:
                    await self.stream_response.input_stream.close()
                except Exception:
                    pass

        except Exception as e:
            logger.error(f"[bedrock] Error stopping session: {e}")

        # Cancel background tasks
        for task in [self.response_task, self.sender_task, self._audio_flush_task, self._text_trickle_task]:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

        # Reset state
        self._audio_accum.clear()
        self.stream_response = None
        self.response_task = None
        self.sender_task = None
        self._audio_flush_task = None
        self._text_trickle_task = None
        logger.info("[bedrock] Session stopped")

    async def handle_turn_complete(self):
        """Frontend VAD detected end-of-speech.

        With interactive: True, Bedrock handles turn detection
        internally. We do NOT gate audio — audio flows continuously
        for the entire session. This signal is informational only.
        """
        if not self.is_active or self.stream_response is None:
            return
        logger.info("[bedrock] User turn complete (informational, audio NOT gated)")

    async def handle_interrupt(self):
        """Silences the current AI output."""
        self.is_interrupted = True
        self._audio_accum.clear()
        self.audio_buffer.clear()
        self._trickle_active = False
        self._pending_transcript_chunk = ""
        logger.info("[bedrock] Interrupt: audio buffers cleared, trickle stopped")

    # ── Tool Execution ──────────────────────────────────────────────────

    def _execute_tool(self, tool_name: str, tool_input: dict) -> str:
        """
        Execute a tool locally and return the result message.
        The result is sent back to Bedrock as a toolResult event
        so the model can incorporate it into its response.
        """
        if tool_name == "calculate_unit_economics":
            try:
                price = float(tool_input.get("price", 0.0))
                variable_cost = float(tool_input.get("variable_cost", 0.0))
                
                cm = price - variable_cost
                cm_percent = (cm / price) * 100 if price > 0 else 0.0
                
                logger.info(f"[tool] Unit economics calculated: CM={cm}, CM%={cm_percent}")
                return f"Calculation Result:\nContribution Margin: {cm:.2f}\nContribution Margin Percentage: {cm_percent:.2f}%"
            except Exception as e:
                logger.error(f"[tool] Error calculating unit economics: {e}")
                return f"Failed to calculate unit economics: {e}"

        elif tool_name == "calculate_cash_runway":
            try:
                cash_balance = float(tool_input.get("cash_balance", 0.0))
                revenue = float(tool_input.get("revenue", 0.0))
                fixed_cost = float(tool_input.get("fixed_cost", 0.0))
                variable_cost = float(tool_input.get("variable_cost", 0.0))
                
                burn_rate = fixed_cost + variable_cost - revenue
                if burn_rate > 0:
                    runway = cash_balance / burn_rate
                    result_text = f"Calculation Result:\nMonthly Burn Rate: {burn_rate:.2f}\nCash Runway: {runway:.2f} months"
                else:
                    result_text = f"Calculation Result:\nMonthly Burn Rate is negative (profitable): {burn_rate:.2f}\nCash Runway is infinite."
                
                logger.info(f"[tool] Cash runway calculated: {result_text}")
                return result_text
            except Exception as e:
                logger.error(f"[tool] Error calculating cash runway: {e}")
                return f"Failed to calculate cash runway: {e}"

        elif tool_name == "calculate_break_even":
            try:
                fixed_cost = float(tool_input.get("fixed_cost", 0.0))
                cm = tool_input.get("contribution_margin")
                
                if cm is None:
                    price = float(tool_input.get("price", 0.0))
                    vc = float(tool_input.get("variable_cost", 0.0))
                    if price == 0 and vc > 0: price = vc * 1.5 # Estimate if price missing
                    cm = price - vc
                else:
                    cm = float(cm)
                
                if cm > 0:
                    break_even = fixed_cost / cm
                    result_text = f"Calculation Result:\nFixed Cost: {fixed_cost:,.0f}\nContribution Margin: {cm:,.0f}\nBreak-even Orders: {break_even:,.2f} units"
                else:
                    result_text = "Calculation Result:\nCannot calculate break-even because contribution margin is not positive."
                
                logger.info(f"[tool] Break-even calculated: {result_text}")
                return result_text
            except Exception as e:
                logger.error(f"[tool] Error calculating break-even: {e}")
                return f"Failed to calculate break-even: {e}"

        elif tool_name == "calculate_discount_impact":
            try:
                price = float(tool_input.get("price", 0.0))
                discount_pct = float(tool_input.get("discount_pct", 0.0))
                cost = float(tool_input.get("cost", 0.0))
                
                # Handle cases where agent passes 10 instead of 0.10 for 10%
                if discount_pct > 1.0:
                    discount_pct = discount_pct / 100.0
                    
                new_price = price * (1 - discount_pct)
                new_cm = new_price - cost
                new_cm_pct = (new_cm / new_price) * 100 if new_price > 0 else 0.0
                
                result_text = f"Calculation Result:\nNew Price: {new_price:.2f}\nNew Contribution Margin: {new_cm:.2f}\nNew CM Percentage: {new_cm_pct:.2f}%"
                
                logger.info(f"[tool] Discount impact calculated: {result_text}")
                return result_text
            except Exception as e:
                logger.error(f"[tool] Error calculating discount impact: {e}")
                return f"Failed to calculate discount impact: {e}"

        elif tool_name == "calculate_growth_metrics":
            try:
                aov = float(tool_input.get("aov", 0.0))
                cogs = float(tool_input.get("cogs", 0.0))
                churn_rate = float(tool_input.get("churn_rate", 0.0))
                marketing_spend = float(tool_input.get("marketing_spend", 0.0))
                new_customers = float(tool_input.get("new_customers", 0.0))
                
                # Assume 1 customer if none provided to avoid div by zero in CAC
                if new_customers <= 0:
                    new_customers = 1 if marketing_spend == 0 else 0 
                
                # Logic
                gross_profit = aov - cogs
                gross_margin_pct = (gross_profit / aov * 100) if aov > 0 else 0
                cac = (marketing_spend / new_customers) if new_customers > 0 else 0
                churn_decimal = churn_rate / 100 if churn_rate > 0 else 0.01
                ltv = (aov * (gross_margin_pct / 100)) / churn_decimal
                payback = (cac / gross_profit) if gross_profit > 0 else 0
                ltv_cac_ratio = (ltv / cac) if cac > 0 else 0
                
                status = "healthy" if ltv_cac_ratio >= 3 else "at risk"
                
                # Conversational result for voice
                result_text = (
                    f"The growth analysis shows a gross margin of {gross_margin_pct:.1f} percent. "
                    f"Your customer acquisition cost is {cac:.2f} rupees, and the lifetime value is estimated at {ltv:.2f} rupees. "
                    f"The LTV to CAC ratio is {ltv_cac_ratio:.1f}x, which is {status}. "
                    f"It will take approximately {payback:.1f} months to recover the acquisition cost per customer."
                )
                
                logger.info(f"[tool] Growth metrics calculated (conversational): {result_text}")
                return result_text
            except Exception as e:
                logger.error(f"[tool] Error calculating growth metrics: {e}")
                return f"I encountered an error while calculating those metrics. Please check the values and try again."

        elif tool_name == "search_knowledge_base":
            # On-demand RAG retrieval.
            #
            # Priority order:
            #   1. The main pgvector + Bedrock RAG pipeline
            #      (`tools.rag_search.search_knowledge_base`). This is the
            #      same store the /chat path queries, so voice cites the
            #      same Microsoft documents and benefits from the existing
            #      DeepSeek + Ollama LLM fallback at the engine layer.
            #   2. Local FAISS long-term memory — used only when
            #      DATABASE_URL is unset (i.e. pgvector isn't configured)
            #      OR pgvector returns no hits for the query.
            #
            # We do not dump passages into a fresh session prompt — the
            # LLM decides per-turn whether to call this tool, which keeps
            # the prompt cheap.
            try:
                query = str(tool_input.get("query", "")).strip()
                if not query:
                    return "search_knowledge_base requires a non-empty query."

                top_k_raw = tool_input.get("top_k", 3)
                try:
                    top_k = max(1, min(5, int(top_k_raw)))
                except (TypeError, ValueError):
                    top_k = 3

                # ── 1. Try the main pgvector RAG pipeline first ─────────
                pgvector_block = ""
                try:
                    from app.rag_engine.db import is_configured as _rag_configured
                    if _rag_configured():
                        from app.tools.rag_search import search_knowledge_base as _rag_search
                        pgvector_block = (_rag_search(query, top_k=top_k) or "").strip()
                except Exception as exc:
                    logger.warning(
                        f"[tool] pgvector RAG path failed ({exc!s}); "
                        f"falling back to local FAISS store"
                    )
                    pgvector_block = ""

                if pgvector_block:
                    logger.info(
                        f"[tool] search_knowledge_base · pgvector hit "
                        f"for query={query[:80]!r}"
                    )
                    # The rag_search formatter already includes source
                    # filenames + delimiter lines, which works fine for
                    # voice. Prefix a short instruction so the LLM
                    # remembers to cite the filename out loud.
                    return (
                        "Knowledge base passages (cite the source filename "
                        "in your reply):\n\n"
                        + pgvector_block
                    )

                # ── 2. Fall back to local FAISS (legacy / offline path) ──
                emb = self.agent.embedding_service.generate_embedding(query)
                hits = self.agent.long_term.search(
                    query_embedding=emb,
                    top_k=top_k,
                    score_threshold=1.5,
                )
                if not hits:
                    return (
                        "No relevant passages found in the knowledge base. "
                        "Say so to the user and ask one clarifying question."
                    )

                # Format for voice consumption: each passage prefixed by
                # source filename, separated by blank lines. The LLM
                # quotes from these and cites the filename.
                blocks: list[str] = []
                for i, h in enumerate(hits, 1):
                    chunk = h.chunk
                    src = getattr(chunk, "source", "unknown")
                    text = (getattr(chunk, "text", "") or "").strip()
                    # Cap each passage so the toolResult message stays
                    # small — voice doesn't need full chunks, just the
                    # gist. 600 chars is plenty for one quoted sentence.
                    if len(text) > 600:
                        text = text[:597].rstrip() + "…"
                    blocks.append(f"[{i}] Source: {src}\n{text}")

                logger.info(
                    f"[tool] search_knowledge_base · FAISS hit {len(hits)} "
                    f"passages for query={query[:80]!r}"
                )
                return (
                    "Knowledge base passages (cite the source filename in your reply):\n\n"
                    + "\n\n".join(blocks)
                )
            except Exception as e:
                logger.error(f"[tool] search_knowledge_base failed: {e}")
                return (
                    "The knowledge base lookup failed. Apologise briefly and ask "
                    "the user to repeat the question."
                )

        else:
            logger.warning(f"[tool] Unknown tool: {tool_name}")
            return f"Unknown tool: {tool_name}"
