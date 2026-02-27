"""
Voice AI Assistant - Core Pipeline
Real-time: LLM streams → TTS speaks each sentence → transcript shows simultaneously.
"""

import asyncio
import logging
import signal
import sys
import re
from typing import Optional

import pyaudio
from dotenv import load_dotenv

from .stt import DeepgramSTT
from .llm import OpenAILLM
from .tts import ElevenLabsTTS
from .transcript import TranscriptDisplay

load_dotenv()
logger = logging.getLogger(__name__)


class VoiceAssistant:

    def __init__(self):
        self.stt        = DeepgramSTT()
        self.llm        = OpenAILLM()
        self.tts        = ElevenLabsTTS()
        self.transcript = TranscriptDisplay()

        self._running    = False
        self._speaking   = False
        self._processing = False
        self.conversation_history = []

        self.CHUNK    = 1024
        self.FORMAT   = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE     = 16000

        self._audio      = None
        self._mic_stream = None

    async def start(self):
        self._running = True
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))
        self.transcript.print_header()
        try:
            await self._run_pipeline()
        except Exception as e:
            logger.error(f"Pipeline error: {e}", exc_info=True)
        finally:
            await self.stop()

    async def stop(self):
        if not self._running:
            return
        self._running = False
        self.transcript.print_footer()
        if self._mic_stream:
            self._mic_stream.stop_stream()
            self._mic_stream.close()
        if self._audio:
            self._audio.terminate()
        await self.stt.close()
        await self.tts.close()
        sys.exit(0)

    async def _run_pipeline(self):
        self._audio = pyaudio.PyAudio()
        transcript_queue = asyncio.Queue()

        await self.stt.start(
            on_partial=self._on_partial_transcript,
            on_final=lambda text: asyncio.create_task(
                self._on_final_transcript(text, transcript_queue)
            )
        )

        self._mic_stream = self._audio.open(
            format=self.FORMAT,
            channels=self.CHANNELS,
            rate=self.RATE,
            input=True,
            frames_per_buffer=self.CHUNK,
        )

        self.transcript.print_listening()
        await asyncio.gather(
            self._mic_reader(),
            self._response_handler(transcript_queue),
        )

    async def _mic_reader(self):
        loop = asyncio.get_event_loop()
        while self._running:
            try:
                audio_data = await loop.run_in_executor(
                    None,
                    lambda: self._mic_stream.read(self.CHUNK, exception_on_overflow=False)
                )
                await self.stt.send_audio(audio_data)
            except Exception as e:
                if self._running:
                    logger.error(f"Mic reader error: {e}")
                await asyncio.sleep(0.01)

    async def _on_partial_transcript(self, text: str):
        if text.strip():
            self.transcript.show_user_partial(text)
            if self._speaking:
                logger.debug("Barge-in detected")
                await self.tts.interrupt()
                self._speaking = False

    async def _on_final_transcript(self, text: str, queue: asyncio.Queue):
        if text.strip() and not self._processing:
            self.transcript.show_user_final(text)
            await queue.put(text)

    async def _response_handler(self, queue: asyncio.Queue):
        while self._running:
            try:
                user_text = await asyncio.wait_for(queue.get(), timeout=1.0)
                self._processing = True
                self.conversation_history.append({"role": "user", "content": user_text})

                ai_response = await self._generate_and_speak()

                if ai_response:
                    self.conversation_history.append({"role": "assistant", "content": ai_response})

                self._processing = False
                self.transcript.print_listening()
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Response handler error: {e}", exc_info=True)
                self._processing = False

    async def _generate_and_speak(self) -> Optional[str]:
        """
        Pipeline:
          LLM tokens → sentence buffer → sentence queue (fast producer)
                                              ↓
                                       TTS worker (slow consumer)
                                       - prints sentence to terminal
                                       - speaks sentence
                                       Both happen sentence by sentence, in order.

        LLM producer and TTS consumer run as TWO separate concurrent tasks.
        Producer fills the queue as fast as GPT streams.
        Consumer drains queue one sentence at a time, print+speak together.
        """
        self._speaking = True
        full_response  = ""
        self.transcript.start_ai_response()

        sentence_queue = asyncio.Queue()
        done_event     = asyncio.Event()

        # Start TTS consumer task immediately (runs concurrently with LLM)
        consumer_task = asyncio.create_task(
            self._tts_consumer(sentence_queue, done_event)
        )

        try:
            buffer = ""
            async for token in self.llm.stream(self.conversation_history):
                if not self._running or not self._speaking:
                    break

                full_response += token
                buffer        += token

                chunk = self._extract_chunk(buffer)
                if chunk:
                    buffer = buffer[len(chunk):]
                    await sentence_queue.put(chunk.strip())

            # Flush remainder
            if buffer.strip() and self._speaking:
                await sentence_queue.put(buffer.strip())

        except Exception as e:
            logger.error(f"LLM stream error: {e}", exc_info=True)

        # Signal consumer that production is done, then wait for it to finish
        await sentence_queue.put(None)
        await consumer_task

        self._speaking = False
        self.transcript.end_ai_response()
        return full_response

    async def _tts_consumer(self, queue: asyncio.Queue, done_event: asyncio.Event):
        """
        Consumes sentence chunks as soon as they arrive.
        For each chunk:
          1. Print to terminal  ← user sees text
          2. Speak via TTS      ← user hears voice
        Steps 1 and 2 happen together per sentence, not after all sentences.
        """
        while True:
            chunk = await queue.get()
            if chunk is None:
                break
            if not chunk or not self._speaking:
                continue

            # Print this sentence NOW
            self.transcript.show_ai_chunk(chunk)

            # Speak this sentence (awaits completion before next sentence)
            await self.tts.speak(chunk)

    # ── Chunking ───────────────────────────────────────────────────────────

    _SENTENCE_RE = re.compile(r'[.!?]["\']?\s')
    _CLAUSE_RE   = re.compile(r'[,;:]\s')

    def _extract_chunk(self, text: str) -> Optional[str]:
        for m in self._SENTENCE_RE.finditer(text):
            if m.end() >= 8:
                return text[:m.end()]
        if len(text) > 60:
            for m in self._CLAUSE_RE.finditer(text):
                if m.end() >= 25:
                    return text[:m.end()]
        if len(text) > 100:
            split = text[:100].rfind(' ')
            if split > 40:
                return text[:split + 1]
        return None