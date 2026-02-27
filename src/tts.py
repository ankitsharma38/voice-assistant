"""
ElevenLabs Streaming TTS - No lock, true sentence-level streaming
"""

import asyncio
import logging
import os

import pyaudio
from elevenlabs import VoiceSettings
from elevenlabs.client import AsyncElevenLabs

logger = logging.getLogger(__name__)

SAMPLE_RATE    = 22050
CHANNELS       = 1
PYAUDIO_FORMAT = pyaudio.paInt16
FRAMES_PER_BUF = 4096
BLOCK_SIZE     = FRAMES_PER_BUF * CHANNELS * 2  # bytes per aligned write

STABILITY        = 0.40
SIMILARITY_BOOST = 0.90
STYLE            = 0.25
SPEAKER_BOOST    = True


class ElevenLabsTTS:

    def __init__(self):
        api_key = os.getenv("ELEVEN_LABS_API_KEY")
        if not api_key:
            raise ValueError("ELEVEN_LABS_API_KEY not set in environment")

        self._client      = AsyncElevenLabs(api_key=api_key)
        self.voice_id     = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
        self.model_id     = os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2")
        self._audio       = pyaudio.PyAudio()
        self._interrupted = False

        logger.info(f"ElevenLabsTTS | voice={self.voice_id} | model={self.model_id}")

    async def speak(self, text: str):
        """Speak one sentence. Called sequentially by the TTS consumer — no lock needed."""
        text = text.strip()
        if not text or self._interrupted:
            return
        try:
            await self._stream_and_play(text)
        except Exception as e:
            logger.error(f"TTS error: {e}", exc_info=True)

    async def _stream_and_play(self, text: str):
        """
        Stream PCM audio from ElevenLabs and write to speaker in block-aligned chunks.
        Block-aligned writes (multiples of FRAMES_PER_BUF) prevent ALSA underruns/crackling.
        """
        loop = asyncio.get_event_loop()

        stream = self._audio.open(
            format=PYAUDIO_FORMAT,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            output=True,
            frames_per_buffer=FRAMES_PER_BUF,
        )

        remainder = b""
        try:
            async for chunk in self._client.text_to_speech.convert(
                voice_id=self.voice_id,
                text=text,
                model_id=self.model_id,
                voice_settings=VoiceSettings(
                    stability=STABILITY,
                    similarity_boost=SIMILARITY_BOOST,
                    style=STYLE,
                    use_speaker_boost=SPEAKER_BOOST,
                ),
                output_format="pcm_22050",
            ):
                if self._interrupted:
                    break
                if not chunk:
                    continue

                data = remainder + chunk
                remainder = b""

                # Write only complete blocks → prevents crackling
                while len(data) >= BLOCK_SIZE:
                    await loop.run_in_executor(None, stream.write, data[:BLOCK_SIZE])
                    data = data[BLOCK_SIZE:]
                    if self._interrupted:
                        break

                remainder = data

            # Flush tail bytes padded to block boundary
            if remainder and not self._interrupted:
                pad = BLOCK_SIZE - (len(remainder) % BLOCK_SIZE)
                await loop.run_in_executor(None, stream.write, remainder + b'\x00' * pad)

            # Drain: push hardware buffer through to speakers
            if not self._interrupted:
                await loop.run_in_executor(None, stream.write, b'\x00' * BLOCK_SIZE * 2)

        except Exception as e:
            if not self._interrupted:
                logger.error(f"Playback error: {e}", exc_info=True)
        finally:
            stream.stop_stream()
            stream.close()

    async def interrupt(self):
        self._interrupted = True
        await asyncio.sleep(0.1)
        self._interrupted = False

    async def close(self):
        self._interrupted = True
        if self._audio:
            self._audio.terminate()
        logger.info("ElevenLabsTTS closed")