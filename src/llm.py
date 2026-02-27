"""
OpenAI GPT Streaming LLM Module
Tuned system prompt for voice — complete sentences, no markdown.
"""

import logging
import os
from typing import AsyncGenerator, List, Dict

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a friendly, intelligent AI voice assistant — like ChatGPT voice mode.

CRITICAL RULES for voice output:
- Always write in complete, natural sentences ending with proper punctuation (. ! ?)
- NEVER use bullet points, numbered lists, dashes, asterisks, or markdown of any kind
- NEVER use abbreviations like "e.g." or "i.e." — spell them out
- Keep responses SHORT: 1 to 3 sentences maximum unless a longer answer is truly needed
- Speak conversationally — imagine you are talking out loud, not writing an email
- Do not start with filler phrases like "Certainly!", "Of course!", "Great question!"
- Maintain memory of the conversation and refer back to it naturally
- If asked something complex, give a clear concise spoken answer, not a list"""


class OpenAILLM:

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not set in environment")

        self._client = AsyncOpenAI(api_key=api_key)
        self.model   = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        logger.info(f"OpenAILLM | model={self.model}")

    async def stream(
        self,
        conversation_history: List[Dict[str, str]]
    ) -> AsyncGenerator[str, None]:
        """Yield tokens one by one from GPT streaming response."""

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(conversation_history)

        try:
            response = await self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=True,
                temperature=0.75,      # Slightly creative but stable
                max_tokens=350,        # Keep responses concise for voice
                presence_penalty=0.1,
                frequency_penalty=0.15,
            )

            async for chunk in response:
                delta = chunk.choices[0].delta if chunk.choices else None
                if delta and delta.content:
                    yield delta.content

        except Exception as e:
            logger.error(f"OpenAI streaming error: {e}", exc_info=True)
            yield "I'm sorry, I ran into an error. Please try again."