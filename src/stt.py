"""
Deepgram Streaming STT Module
Real-time speech-to-text with partial and final transcript callbacks
"""

import asyncio
import logging
import os
from typing import Callable, Optional

from deepgram import (
    DeepgramClient,
    DeepgramClientOptions,
    LiveTranscriptionEvents,
    LiveOptions,
)

logger = logging.getLogger(__name__)


class DeepgramSTT:
    """
    Streaming STT via Deepgram WebSocket API
    
    Provides:
    - Partial transcripts (live while user speaks)
    - Final transcripts (confirmed after silence detection)
    - Endpointing for natural turn-taking
    """

    def __init__(self):
        api_key = os.getenv("DEEPGRAM_API_KEY")
        if not api_key:
            raise ValueError("DEEPGRAM_API_KEY not set in environment")

        self._client = DeepgramClient(
            api_key,
            config=DeepgramClientOptions(
                options={"keepalive": "true"}
            )
        )

        self._connection = None
        self._on_partial: Optional[Callable] = None
        self._on_final: Optional[Callable] = None
        self._audio_queue = asyncio.Queue()
        self._connected = False

        logger.info("DeepgramSTT initialized")

    async def start(
        self,
        on_partial: Callable[[str], None],
        on_final: Callable[[str], None]
    ):
        """Start the Deepgram streaming connection"""
        self._on_partial = on_partial
        self._on_final = on_final

        self._connection = self._client.listen.asyncwebsocket.v("1")

        # Register event handlers
        self._connection.on(LiveTranscriptionEvents.Transcript, self._on_transcript)
        self._connection.on(LiveTranscriptionEvents.Error, self._on_error)
        self._connection.on(LiveTranscriptionEvents.Close, self._on_close)

        # Configure Deepgram options for low latency
        options = LiveOptions(
            model="nova-2",
            language="en-US",
            encoding="linear16",
            sample_rate=16000,
            channels=1,
            # Enable smart formatting
            smart_format=True,
            # Enable endpointing for natural pauses
            endpointing=300,           # ms of silence before finalizing
            utterance_end_ms="1000",   # Force final after 1s silence
            # Interim results for live display
            interim_results=True,
            # VAD (Voice Activity Detection)
            vad_events=True,
            # Punctuation
            punctuate=True,
        )

        result = await self._connection.start(options)
        if not result:
            raise ConnectionError("Failed to connect to Deepgram")

        self._connected = True
        logger.info("Deepgram STT connected")

    async def send_audio(self, audio_data: bytes):
        """Send audio chunk to Deepgram"""
        if self._connected and self._connection:
            try:
                await self._connection.send(audio_data)
            except Exception as e:
                logger.error(f"Error sending audio to Deepgram: {e}")

    async def _on_transcript(self, *args, **kwargs):
        """Handle transcript events from Deepgram"""
        try:
            result = kwargs.get("result")
            if not result:
                return

            if not result.channel or not result.channel.alternatives:
                return

            transcript = result.channel.alternatives[0].transcript

            if not transcript:
                return

            if result.is_final:
                # Final transcript - user finished speaking
                if self._on_final:
                    await self._on_final(transcript)
            else:
                # Partial transcript - user is still speaking
                if self._on_partial:
                    await self._on_partial(transcript)

        except Exception as e:
            logger.error(f"Transcript handler error: {e}", exc_info=True)

    async def _on_error(self, *args, **kwargs):
        """Handle Deepgram errors"""
        error = kwargs.get("error")
        logger.error(f"Deepgram error: {error}")

    async def _on_close(self, *args, **kwargs):
        """Handle connection close"""
        self._connected = False
        logger.info("Deepgram connection closed")

    async def close(self):
        """Close the Deepgram connection"""
        if self._connection and self._connected:
            await self._connection.finish()
            self._connected = False
            logger.info("Deepgram STT closed")
