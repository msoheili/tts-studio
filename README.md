# TTS Studio

A multi-engine text-to-speech web application that combines Apple TTS, Microsoft Edge TTS, Coqui TTS, Piper TTS, and Meta's MMS into a single unified interface.

## Features

- **Multiple TTS Engines**: Apple (macOS native), Edge (Microsoft neural voices), Coqui, Piper, MMS, and espeak-ng
- **600+ Voices**: Access to hundreds of voices across multiple languages
- **Offline Support**: Apple TTS, Piper, Coqui, MMS, and espeak-ng work without internet
- **Persian/Farsi Support**: Multiple Persian voices via Piper and MMS
- **German Voices**: 11+ German voices with male/female options
- **Web Interface**: Clean, modern UI for text-to-speech conversion
- **Audio Download**: Generate and download WAV/MP3 files
- **Speed Control**: Adjustable speech rate

## Requirements

- macOS (for Apple TTS and `say` command)
- Python 3.10+
- Docker (for Coqui, Piper, and MMS engines)
- espeak-ng (optional, for offline basic TTS)

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/tts-studio.git
cd tts-studio
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Install espeak-ng (optional, for offline basic TTS)

```bash
brew install espeak-ng
```

### 4. Build and start Docker containers

```bash
docker compose build
docker compose up -d
```

This will start three TTS services:
- **Coqui TTS** on port 5001 (English, German, French)
- **Piper TTS** on port 5002 (Persian, English, German with multiple voices)
- **MMS TTS** on port 5003 (16+ languages including Persian)

### 5. Start the main server

```bash
uvicorn main:app --host 0.0.0.0 --port 3333
```

### 6. Open the web interface

Navigate to http://localhost:3333

## Available Voices

### Apple TTS (macOS native)
- Premium, Enhanced, and Default quality voices
- Multiple languages
- Works offline

### Edge TTS (Microsoft)
- Neural voices with natural prosody
- 300+ voices
- Requires internet connection

### Piper TTS (Docker)
- Fast neural TTS
- Persian: Amir (Male)
- German: Thorsten, Thorsten Emotional, Eva K, Karlsson, Kerstin, Ramona, Pavoque
- English: Lessac

### Coqui TTS (Docker)
- High-quality neural TTS
- German: Thorsten, Thorsten VITS, CSS10 Neon
- English: LJSpeech, VCTK
- French: Mai, CSS10

### MMS TTS (Docker)
- Meta's Massively Multilingual Speech
- 16+ languages including Persian, Arabic, Chinese, Japanese, Korean, etc.

### espeak-ng
- Basic offline TTS
- 100+ languages
- Lower quality but always available

## API Endpoints

### `GET /`
Web interface

### `GET /voices`
List all available voices

### `POST /speak`
Play audio through server speakers (preview)

```json
{
  "text": "Hello world",
  "voice": "com.apple.voice.premium.en-US.Samantha",
  "rate": 0
}
```

### `POST /synthesize`
Generate and download audio file

```json
{
  "text": "Hello world",
  "voice": "edge:en-US-JennyNeural",
  "rate": 0
}
```

## Docker Services

### Managing containers

```bash
# Start all services
docker compose up -d

# Stop all services
docker compose down

# View logs
docker compose logs -f

# Restart a specific service
docker compose restart piper
```

### Service health checks

```bash
curl http://localhost:5001/health  # Coqui
curl http://localhost:5002/health  # Piper
curl http://localhost:5003/health  # MMS
```

## Project Structure

```
tts-studio/
├── main.py              # Main FastAPI application
├── requirements.txt     # Python dependencies
├── docker-compose.yml   # Docker orchestration
├── docker/
│   ├── coqui/
│   │   ├── Dockerfile
│   │   └── server.py
│   ├── piper/
│   │   ├── Dockerfile
│   │   └── server.py
│   └── mms/
│       ├── Dockerfile
│       └── server.py
└── README.md
```

## License

MIT License
