"""
Real-time Transcript Display
Text appears in sync with speech — chunk by chunk, not token by token.
"""

import sys
from datetime import datetime


class Colors:
    RESET        = "\033[0m"
    BOLD         = "\033[1m"
    DIM          = "\033[2m"
    USER         = "\033[96m"
    USER_PARTIAL = "\033[36m"
    AI           = "\033[92m"
    AI_LABEL     = "\033[32m"
    SYSTEM       = "\033[93m"
    HEADER       = "\033[95m"
    SEP          = "\033[90m"


class TranscriptDisplay:

    def __init__(self):
        self._last_user_partial = ""
        self._ai_header_printed = False

    def print_header(self):
        print()
        print(f"{Colors.HEADER}{Colors.BOLD}{'═' * 60}{Colors.RESET}")
        print(f"{Colors.HEADER}{Colors.BOLD}  🎙️  Voice AI Assistant  {Colors.RESET}")
        print(f"{Colors.HEADER}{Colors.BOLD}  STT: Deepgram  |  LLM: GPT  |  TTS: ElevenLabs{Colors.RESET}")
        print(f"{Colors.HEADER}{Colors.BOLD}{'═' * 60}{Colors.RESET}")
        print(f"{Colors.DIM}  Press Ctrl+C to exit{Colors.RESET}")
        print()

    def print_footer(self):
        print()
        print(f"\n{Colors.SEP}{'─' * 60}{Colors.RESET}")
        print(f"{Colors.SYSTEM}  Session ended. Goodbye!{Colors.RESET}")
        print(f"{Colors.SEP}{'─' * 60}{Colors.RESET}\n")

    def print_listening(self):
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"\n{Colors.SEP}[{timestamp}] {Colors.SYSTEM}🎤 Listening...{Colors.RESET}")

    def show_user_partial(self, text: str):
        if text == self._last_user_partial:
            return
        self._last_user_partial = text
        sys.stdout.write(f"\r{Colors.USER_PARTIAL}👤 (speaking): {text}{Colors.RESET}   ")
        sys.stdout.flush()

    def show_user_final(self, text: str):
        sys.stdout.write("\r" + " " * 80 + "\r")
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"{Colors.USER}{Colors.BOLD}👤 You [{timestamp}]:{Colors.RESET} {Colors.USER}{text}{Colors.RESET}")
        self._last_user_partial = ""

    def start_ai_response(self):
        """Print the AI label — text will follow chunk by chunk."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"{Colors.AI_LABEL}{Colors.BOLD}🤖 AI [{timestamp}]:{Colors.RESET} ", end="", flush=True)
        self._ai_header_printed = True

    def show_ai_chunk(self, chunk: str):
        """Print one sentence chunk — called just before it's spoken."""
        print(f"{Colors.AI}{chunk}{Colors.RESET} ", end="", flush=True)

    # Keep for backward compat (no longer used but won't break if called)
    def show_ai_token(self, token: str):
        pass

    def end_ai_response(self):
        if self._ai_header_printed:
            print()
            self._ai_header_printed = False