# 🎙️ Voice AI Assistant

Real-time bi-directional voice conversation powered by
**Deepgram STT**,
**OpenAI GPT**, and
**ElevenLabs TTS** — works entirely in your terminal, like ChatGPT voice mode.

---

## 📁 Project Structure

```
voice_assistant/
├── main.py                  # Entry point
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variable template
├── .env                     # Your API keys (create from .env.example)
├── logs/
│   └── assistant.log        # Detailed debug logs
└── src/
    ├── __init__.py
    ├── assistant.py         # Core pipeline orchestrator
    ├── stt.py               # Deepgram streaming STT
    ├── llm.py               # OpenAI GPT streaming LLM
    ├── tts.py               # ElevenLabs streaming TTS
    └── transcript.py        # Real-time terminal display
```

---

## ⚡ Setup Instructions

### 1. Prerequisites

- **Python 3.10 or higher**
- **PortAudio** (required by PyAudio)

Install PortAudio:

```bash
# macOS
brew install portaudio

# Ubuntu / Debian
sudo apt-get install portaudio19-dev python3-dev

# Windows
# PyAudio includes PortAudio binaries — no extra install needed
```

---

### 2. Create & Activate Virtual Environment

```bash
# Navigate to project folder
cd voice_assistant

# Create virtual environment
python3 -m venv venv

# ── Activate ──────────────────────────────────
# macOS / Linux:
source venv/bin/activate

# Windows (Command Prompt):
venv\Scripts\activate.bat

# Windows (PowerShell):
venv\Scripts\Activate.ps1

# You should see (venv) in your prompt when active
```

---

### 3. Install Dependencies

```bash
# With venv activated:
pip install --upgrade pip
pip install -r requirements.txt
```

---

### 4. Configure API Keys

```bash
# Copy the example env file
cp .env.example .env

# Edit .env and add your API keys
nano .env       # Linux/macOS
notepad .env    # Windows
```

Fill in these three keys:

```
DEEPGRAM_API_KEY=your_deepgram_api_key
ELEVEN_LABS_API_KEY=your_elevenlabs_api_key
OPENAI_API_KEY=your_openai_api_key
```

Get your keys:

- **Deepgram**: https://console.deepgram.com (free tier available)
- **ElevenLabs**: https://elevenlabs.io/app/settings/api-keys (free tier available)
- **OpenAI**: https://platform.openai.com/api-keys

---

### 5. Run the Assistant

```bash
# With venv activated and .env configured:
python main.py
```

You'll see:

```
✅ All API keys loaded successfully

════════════════════════════════════════════════════════════
  🎙️  Voice AI Assistant
  STT: Deepgram  |  LLM: GPT  |  TTS: ElevenLabs
════════════════════════════════════════════════════════════
  Press Ctrl+C to exit

[14:32:01] 🎤 Listening...
👤 (speaking): Hello, how are...          ← live partial transcript
👤 You [14:32:03]: Hello, how are you?    ← confirmed final transcript
🤖 AI [14:32:03]: I'm doing great, thanks for asking! ...  ← streaming response
```

**To stop:** Press `Ctrl+C`

---

## 🔥 How the Streaming Pipeline Works

```
┌─────────────────────────────────────────────────────────────────┐
│                    REAL-TIME PIPELINE                            │
│                                                                  │
│  Microphone                                                      │
│      │                                                           │
│      ▼  [16kHz PCM chunks ~10ms]                                │
│  ┌──────────────────────────────┐                               │
│  │     Deepgram WebSocket       │  ← Always-on streaming STT    │
│  │     (nova-2 model)           │                               │
│  │                              │                               │
│  │  ├─ Partial transcript ─────►│── Live display while speaking │
│  │  └─ Final transcript ───────►│── Triggers LLM when done      │
│  └──────────────────────────────┘                               │
│                 │                                                │
│                 ▼ [Confirmed user utterance]                     │
│  ┌──────────────────────────────┐                               │
│  │     OpenAI GPT (streaming)   │  ← Token-by-token generation  │
│  │     + conversation history   │                               │
│  │                              │                               │
│  │  token → token → token ─────►│── Live display as generated   │
│  └──────────────────────────────┘                               │
│                 │                                                │
│                 ▼ [Tokens buffered into sentence chunks]         │
│  ┌──────────────────────────────┐                               │
│  │  ElevenLabs TTS (streaming)  │  ← Speaks WHILE generating    │
│  │  eleven_turbo_v2_5 model     │                               │
│  │  PCM output format           │                               │
│  └──────────────────────────────┘                               │
│                 │                                                │
│                 ▼ [Raw PCM audio chunks]                         │
│            Speakers                                              │
└─────────────────────────────────────────────────────────────────┘
```

### Key Latency Optimizations

| Technique                 | Impact                                               |
| ------------------------- | ---------------------------------------------------- |
| Deepgram `nova-2` model   | Fastest STT model available                          |
| `endpointing=300ms`       | Quick turn detection                                 |
| `eleven_turbo_v2_5`       | Lowest latency TTS model                             |
| `output_format=pcm_22050` | Raw PCM skips MP3 decode overhead                    |
| Sentence-chunked TTS      | AI speaks first sentence before finishing generation |
| Async throughout          | No blocking I/O anywhere in pipeline                 |

### Barge-in (Interrupt) Flow

```
AI speaking...
    │
    User starts talking → Deepgram detects speech → partial transcript fires
    │
    assistant._on_partial_transcript() detects self._speaking == True
    │
    Calls tts.interrupt() → sets self._interrupted = True
    │
    Current TTS audio chunk stops playing
    │
    LLM generation also halted
    │
    User's speech → new LLM response starts
```

---

## 🔧 Configuration Options

Edit `.env` to customize:

```bash
# Use GPT-4o for highest quality (slower, more expensive)
OPENAI_MODEL=gpt-4o

# Use a different ElevenLabs voice
ELEVENLABS_VOICE_ID=pNInz6obpgDQGcFmaJgB   # Adam

# Use highest quality TTS (slower)
ELEVENLABS_MODEL=eleven_multilingual_v2
```

---

## 🐛 Troubleshooting

**No microphone input detected:**

```bash
# List audio devices
python3 -c "import pyaudio; p=pyaudio.PyAudio(); [print(i, p.get_device_info_by_index(i)['name']) for i in range(p.get_device_count())]"
```

**PyAudio install fails on macOS:**

```bash
brew install portaudio
pip install pyaudio
```

**PyAudio install fails on Linux:**

```bash
sudo apt-get install portaudio19-dev
pip install pyaudio
```

**Check logs for errors:**

```bash
tail -f logs/assistant.log
```

---

## 📦 Dependencies

| Package         | Version | Purpose                    |
| --------------- | ------- | -------------------------- |
| `deepgram-sdk`  | 3.7.7   | Streaming STT              |
| `openai`        | 1.54.5  | GPT streaming              |
| `elevenlabs`    | 1.9.0   | Streaming TTS              |
| `pyaudio`       | 0.2.14  | Mic input + speaker output |
| `python-dotenv` | 1.0.1   | .env loading               |
