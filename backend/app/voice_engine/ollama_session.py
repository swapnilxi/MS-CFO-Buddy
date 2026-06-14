import json
import uuid
import asyncio
import logging
import traceback
import numpy as np
from faster_whisper import WhisperModel
import ollama
import edge_tts
import av
import io

logger = logging.getLogger("voice-engine")

# Load Whisper model globally to avoid reloading on every request
try:
    logger.info("Loading faster-whisper model...")
    whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
    logger.info("Faster-whisper model loaded.")
except Exception as e:
    logger.error(f"Failed to load Whisper: {e}")
    whisper_model = None

class OllamaSession:
    def __init__(self, ws, agent=None):
        self.ws = ws
        self.agent = agent
        self.session_id = str(uuid.uuid4())
        self.audio_buffer = bytearray()
        self.is_running = False
        self.prompt_name = "cfobuddy-ollama"
        self._suppress_idle_after_stop = False

    async def start(self):
        self.is_running = True
        self.audio_buffer.clear()
        self.send_voice_state("listening")
        logger.info(f"[{self.session_id}] OllamaSession started.")

    async def stop(self):
        self.is_running = False
        logger.info(f"[{self.session_id}] OllamaSession stopped.")

    def send_json(self, data: dict):
        asyncio.create_task(self._send_json_async(data))

    async def _send_json_async(self, data: dict):
        try:
            await self.ws.send_json(data)
        except Exception as e:
            pass

    def send_voice_state(self, state: str):
        self.send_json({"type": "state", "value": state})

    async def handle_audio_input(self, data: bytes):
        """Accumulate binary audio data."""
        self.audio_buffer.extend(data)

    async def handle_turn_complete(self):
        """
        Triggered when the user stops talking (e.g., releases the mic button).
        Here we process the audio buffer using Whisper, send to Ollama, and stream Edge-TTS.
        """
        if not self.audio_buffer or not whisper_model:
            self.send_voice_state("idle")
            return

        self.send_voice_state("processing")
        
        # 1. Speech-to-Text
        try:
            # Convert 16kHz int16 PCM to float32
            audio_data = np.frombuffer(self.audio_buffer, np.int16).astype(np.float32) / 32768.0
            segments, info = whisper_model.transcribe(audio_data, beam_size=5)
            transcript = " ".join([segment.text for segment in segments]).strip()
        except Exception as e:
            logger.error(f"STT Error: {e}")
            self.send_voice_state("idle")
            return
            
        self.audio_buffer.clear()

        if not transcript:
            self.send_voice_state("idle")
            return

        logger.info(f"[{self.session_id}] User: {transcript}")
        # Send transcript to UI
        self.send_json({
            "type": "transcript",
            "role": "user",
            "text": transcript
        })

        # 2. Add transcript to short-term memory (if agent is passed)
        if self.agent:
            self.agent.short_term.add_message("user", transcript)
            # Fetch context from FAISS
            context_docs = self.agent.long_term.search(transcript, top_k=3)
            context_text = "\n\n".join([d["content"] for d in context_docs])
            system_prompt = "You are CFOBuddy, an expert financial assistant. Be concise, polite, and helpful. Do not use asterisks or formatting."
            if context_text:
                system_prompt += f"\n\nContext:\n{context_text}"
            
            messages = [{"role": "system", "content": system_prompt}]
            for msg in self.agent.short_term.get_history():
                messages.append({"role": msg.role, "content": msg.content})
        else:
            messages = [
                {"role": "system", "content": "You are CFOBuddy. Be concise. Do not use asterisks or markdown formatting."},
                {"role": "user", "content": transcript}
            ]

        # 3. LLM (Ollama) & TTS (Edge-TTS)
        try:
            self.send_voice_state("speaking")
            response_text = ""
            current_sentence = ""
            
            # Stream from Ollama
            stream = ollama.chat(
                model='llama3.2:3b',
                messages=messages,
                stream=True,
            )
            
            for chunk in stream:
                content = chunk['message']['content']
                if content:
                    response_text += content
                    current_sentence += content
                    
                    # Split by sentences to generate audio quickly
                    if any(p in current_sentence for p in ['. ', '? ', '! ', '\n']):
                        await self._generate_and_send_audio(current_sentence)
                        current_sentence = ""
            
            # Flush remaining text
            if current_sentence.strip():
                await self._generate_and_send_audio(current_sentence)

            # Save assistant response to memory
            if self.agent:
                self.agent.short_term.add_message("assistant", response_text)
            
            self.send_json({
                "type": "transcript",
                "role": "assistant",
                "text": response_text
            })
            
            # Send EOF to signal audio playback end
            try:
                await self.ws.send_bytes(b'') 
            except Exception:
                pass

        except Exception as e:
            logger.error(f"LLM/TTS Error: {e}")
            traceback.print_exc()
        
        self.send_voice_state("idle")

    async def _generate_and_send_audio(self, text: str):
        """Generate audio bytes using edge-tts and send to websocket."""
        if not text.strip():
            return
        # Clean text
        clean_text = text.replace('*', '').replace('#', '').strip()
        if not clean_text:
            return
            
        try:
            communicate = edge_tts.Communicate(clean_text, "en-US-ChristopherNeural") # Excellent male voice
            # The frontend expects 24kHz int16 pcm
            
            mp3_bytes = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    mp3_bytes.extend(chunk["data"])
            
            if not mp3_bytes:
                return

            # Decode MP3 to 24kHz int16 Mono PCM using PyAV
            try:
                container = av.open(io.BytesIO(mp3_bytes))
                resampler = av.AudioResampler(format='s16', layout='mono', rate=24000)
                pcm_bytes = bytearray()
                
                for frame in container.decode(audio=0):
                    resampled_frames = resampler.resample(frame)
                    for rf in resampled_frames:
                        pcm_bytes.extend(rf.planes[0].to_bytes())
                
                if pcm_bytes:
                    await self.ws.send_bytes(bytes(pcm_bytes))
            except Exception as e:
                logger.error(f"Error decoding Edge-TTS audio with PyAV: {e}")

        except Exception as e:
            logger.error(f"TTS streaming error: {e}")
