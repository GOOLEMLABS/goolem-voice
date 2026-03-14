# goolem-voice

**Streaming voice pipeline for local AI assistants** — real-time STT → LLM → TTS with sentence-by-sentence audio streaming, multi-assistant support, web search, home automation, vision, face recognition, and presence detection.

Built for low-latency conversational AI on local hardware. No cloud services required.

## Features

- **Streaming sentence-by-sentence TTS** — the assistant starts speaking while the LLM is still generating (~5s latency to first word)
- **Multi-assistant system** — multiple AI personalities on different terminals, with per-user access control via mTLS certificates
- **Three operation modes** — Active (conversation), Guard (surveillance alerts), Sleep (wake-word only)
- **Web search integration** — LLM automatically searches the web via SearXNG when it needs current information
- **Home automation** — voice control of lights, switches, fans, and covers via Home Assistant REST API
- **Vision context** — camera frames analyzed by a vision model, injected as context into conversations
- **Face recognition** — identified people get personalized greetings with memory context
- **Presence detection** — proactive greetings when someone appears in front of the camera
- **Motion detection** — efficient frame filtering using Pillow (only processes frames with significant changes)
- **Persistent memory** — facts extracted from conversations injected into the system prompt
- **Daily digest** — news briefings injected into greetings, personalized per user
- **Mute mode** — suppress proactive greetings on demand ("be quiet for 5 minutes")
- **Wake words** — configurable keywords to wake from sleep/guard modes

## Architecture

```mermaid
sequenceDiagram
    participant U as User
    participant T as Terminal (PWA)
    participant V as Voice Server
    participant S as Senses (STT/TTS)
    participant L as Ollama (LLM)
    participant X as SearXNG

    U->>T: speaks into mic
    T->>V: PCM audio (WebSocket)
    V->>S: audio bytes
    S->>V: transcription text

    alt needs web search
        V->>L: prompt (streaming)
        L->>V: "[SEARCH: query]"
        V->>X: search query
        X->>V: results
        V->>L: prompt + results (streaming)
    end

    loop sentence by sentence (~5s first word)
        L->>V: text sentence
        V->>S: sentence → TTS
        S->>V: PCM audio
        V->>T: audio chunks (WebSocket)
        T->>U: plays audio
    end
```

## Quick Start

### Prerequisites

- Docker and Docker Compose
- NVIDIA GPU with drivers installed (for Ollama)
- A microphone and speakers (on the client side)

### 1. Clone and configure

```bash
git clone https://github.com/GOOLEMLABS/goolem-voice.git
cd goolem-voice
cp .env.example .env
# Edit .env to customize settings
```

### 2. Start the stack

```bash
docker compose up -d
```

This starts:
- **goolem-voice** (port 8002) — the voice pipeline orchestrator
- **goolem-senses** (port 8001) — STT (Whisper) + TTS (Piper) + Vision + Face Recognition
- **ollama** (port 11434) — LLM inference with GPU
- **searxng** (port 8888) — web search engine

### 3. Pull an LLM model

```bash
docker exec goolem-brain ollama pull gemma3:4b
```

### 4. Connect a client

Connect via WebSocket to `ws://localhost:8002/ws/kiosk`. See the [WebSocket Protocol](#websocket-protocol) section below.

## Configuration

All settings are configured via environment variables (prefix `VOICE_`):

| Variable | Default | Description |
|---|---|---|
| `VOICE_SENSES_URL` | `http://goolem-senses:8001` | Senses service URL |
| `VOICE_OLLAMA_URL` | `http://goolem-brain:11434` | Ollama API URL |
| `VOICE_OLLAMA_MODEL` | `gemma3:4b` | LLM model name |
| `VOICE_SYSTEM_PROMPT` | *(built-in)* | System prompt for the LLM |
| `VOICE_MAX_HISTORY` | `10` | Max messages in conversation history |
| `VOICE_HISTORY_TIMEOUT` | `600` | Seconds before auto-clearing history |
| `VOICE_STT_TIMEOUT` | `30` | STT request timeout (seconds) |
| `VOICE_LLM_TIMEOUT` | `120` | LLM request timeout (seconds) |
| `VOICE_TTS_TIMEOUT` | `60` | TTS request timeout (seconds) |
| `VOICE_VISION_TIMEOUT` | `30` | Vision request timeout (seconds) |
| `VOICE_VISION_MAX_AGE` | `60` | Max age of cached vision context (seconds) |
| `VOICE_MOTION_ENABLED` | `1` | Enable motion detection filtering |
| `VOICE_MOTION_THRESHOLD` | `30` | Per-pixel change threshold (0-255) |
| `VOICE_MOTION_MIN_PERCENT` | `2.0` | Min % of changed pixels for motion |
| `VOICE_MEMORY_PATH` | `/data/memory` | Path to user memory files |
| `VOICE_PRESENCE_ENABLED` | `1` | Enable proactive greeting on presence |
| `VOICE_PRESENCE_COOLDOWN` | `300` | Seconds between greetings |
| `VOICE_SEARCH_ENABLED` | `0` | Enable web search via SearXNG |
| `VOICE_SEARXNG_URL` | `http://goolem-search:8888` | SearXNG URL |
| `VOICE_HA_ENABLED` | `0` | Enable Home Assistant integration |
| `VOICE_HA_URL` | `http://localhost:8123` | Home Assistant URL |
| `VOICE_HA_TOKEN` | *(empty)* | Home Assistant long-lived access token |
| `VOICE_ASSISTANTS_PATH` | `/data/voice/assistants.json` | Multi-assistant config file |

## WebSocket Protocol

Connect to `ws://host:8002/ws/kiosk?assistant=default`.

### Client → Server

| Type | Format | Description |
|---|---|---|
| Audio | Binary (PCM int16, 16kHz, mono) | Accumulated in buffer |
| Process | `{"action": "process"}` | Transcribe buffered audio + LLM + TTS |
| Clear | `{"action": "clear"}` | Clear audio buffer and conversation history |
| Frame | `{"action": "frame", "image": "<base64>"}` | Camera frame for vision/faces |
| Playback done | `{"action": "playback_done"}` | Client finished playing TTS audio |

### Server → Client

| Type | Format | Description |
|---|---|---|
| Config | `{"type": "assistant_config", "name": "...", "assistant_id": "...", "eye_style": "..."}` | Sent on connect |
| State | `{"type": "state", "state": "listening\|thinking\|speaking\|idle"}` | UI state updates |
| Mode | `{"type": "mode", "mode": "active\|guard\|sleep"}` | Operation mode changes |
| Transcription | `{"type": "transcription", "text": "..."}` | STT result |
| Response | `{"type": "response", "text": "..."}` | LLM response text |
| Audio start | `{"type": "audio_start", "sample_rate": 22050}` | TTS audio stream begins |
| Audio data | Binary (PCM int16 chunks, 4096 bytes) | TTS audio chunks |
| Audio end | `{"type": "audio_end"}` | TTS audio stream complete |
| Vision | `{"type": "vision", "status": "ok", "description": "..."}` | Vision analysis result |
| Error | `{"type": "error", "message": "..."}` | Error message |

## Multi-Assistant System

Define multiple AI personalities in `data/voice/assistants.json`:

```json
{
  "default": {
    "name": "Assistant",
    "personality": "You are a helpful and friendly AI assistant.",
    "eye_style": "eilik",
    "presence_enabled": true,
    "motion_threshold": 30
  },
  "kids": {
    "name": "Buddy",
    "personality": "You are Buddy, a fun and playful AI friend for kids.",
    "eye_style": "eilik",
    "allowed_users": ["alice"],
    "presence_enabled": true
  }
}
```

Connect to a specific assistant: `ws://host:8002/ws/kiosk?assistant=kids`

### Access Control

When behind a reverse proxy with mTLS, the client certificate CN is passed via the `X-Client-CN` header. If an assistant has `allowed_users` configured, only those CNs can connect (others get WebSocket close code 4003).

## Operation Modes

| Mode | Behavior | Activation |
|---|---|---|
| **Active** | Full conversation, proactive greetings, vision processing | Wake words ("hey assistant", "hello") |
| **Guard** | Monitors for activity, alerts on detected speech/motion | "watch the house", "guard mode" |
| **Sleep** | Dormant, only listens for wake words, ignores camera frames | "goodbye", "good night", "rest" |

## Web Search

When enabled (`VOICE_SEARCH_ENABLED=1`), the LLM can autonomously search the web:

1. User asks about current events, weather, prices, etc.
2. LLM responds with `[SEARCH: optimized query]`
3. Voice server queries SearXNG and injects results into context
4. LLM regenerates response using the search results
5. Search tags are stripped before TTS

## Home Automation

When enabled (`VOICE_HA_ENABLED=1`), the assistant can control smart home devices:

1. Available devices are periodically fetched from Home Assistant
2. Device list is injected into the system prompt
3. LLM includes `[HA: turn_on light.living_room]` in responses
4. Voice server executes the action via HA REST API
5. HA tags are stripped before TTS

Supported domains: `light`, `switch`, `fan`, `climate`, `cover`.

## Integrations

goolem-voice is designed to work with:

- **[goolem-senses](https://github.com/GOOLEMLABS/goolem-senses)** — STT (Whisper), TTS (Piper), Vision (moondream), Face Recognition (DeepFace)
- **[Ollama](https://ollama.ai)** — Local LLM inference (Gemma, LLaMA, Mistral, etc.)
- **[SearXNG](https://github.com/searxng/searxng)** — Privacy-respecting metasearch engine
- **[Home Assistant](https://www.home-assistant.io)** — Smart home platform

## API

### Health Check

```
GET /health
```

Returns:
```json
{
  "status": "ok",
  "config": {
    "senses_url": "http://goolem-senses:8001",
    "ollama_url": "http://goolem-brain:11434",
    "ollama_model": "gemma3:4b"
  }
}
```

## Requirements

- Python 3.12+
- FastAPI, uvicorn, httpx, Pillow
- A Senses-compatible STT/TTS service
- An Ollama-compatible LLM API

## Author

**Pedro Luis Garcia Alonso** — [GOOLEM Labs](https://github.com/GOOLEMLABS)

## License

MIT — see [LICENSE](LICENSE)
