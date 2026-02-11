import os
import uuid
import asyncio
import subprocess
import tempfile
import httpx
from typing import Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from AVFoundation import AVSpeechSynthesisVoice
import edge_tts

app = FastAPI(title="TTS Studio")

OUTPUT_DIR = tempfile.mkdtemp(prefix="tts_")

# Track current say process for stopping
_current_process = None

QUALITY_LABELS = {1: "Default", 2: "Enhanced", 3: "Premium"}

# Build voice ID -> name mapping for say command
_voice_id_to_name = {}

# Cache for edge-tts voices
_edge_voices = None

# Docker service endpoints
DOCKER_SERVICES = {
    "coqui": "http://localhost:5001",
    "piper": "http://localhost:5002",
    "mms": "http://localhost:5003",
}

# Cache for docker service voices
_docker_voices = {}


def _init_voice_map():
    """Build mapping from voice identifier to display name for say command."""
    global _voice_id_to_name
    if _voice_id_to_name:
        return
    for v in AVSpeechSynthesisVoice.speechVoices():
        vid = str(v.identifier())
        vname = str(v.name())
        _voice_id_to_name[vid] = vname


async def _get_edge_voices():
    """Get available edge-tts voices (cached)."""
    global _edge_voices
    if _edge_voices is None:
        _edge_voices = await edge_tts.list_voices()
    return _edge_voices


def _is_edge_voice(voice_id: str) -> bool:
    """Check if this is an edge-tts voice ID."""
    return voice_id and voice_id.startswith("edge:")


def _is_espeak_voice(voice_id: str) -> bool:
    """Check if this is an espeak-ng voice ID."""
    return voice_id and voice_id.startswith("espeak:")


def _get_edge_voice_id(voice_id: str) -> str:
    """Extract the actual edge voice name from our prefixed ID."""
    return voice_id[5:] if voice_id.startswith("edge:") else voice_id


def _get_espeak_voice_id(voice_id: str) -> str:
    """Extract the actual espeak voice code from our prefixed ID."""
    return voice_id[7:] if voice_id.startswith("espeak:") else voice_id


def _get_espeak_voices():
    """Get available espeak-ng voices."""
    result = subprocess.run(["espeak-ng", "--voices"], capture_output=True, text=True)
    voices = []
    for line in result.stdout.strip().split("\n")[1:]:  # Skip header
        parts = line.split()
        if len(parts) >= 4:
            lang = parts[1]
            name = parts[3]
            voices.append({"lang": lang, "name": name})
    return voices


async def _get_docker_voices(service: str):
    """Get voices from a Docker TTS service."""
    global _docker_voices
    if service in _docker_voices:
        return _docker_voices[service]

    url = DOCKER_SERVICES.get(service)
    if not url:
        return []

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{url}/voices")
            if resp.status_code == 200:
                data = resp.json()
                _docker_voices[service] = data.get("voices", [])
                return _docker_voices[service]
    except Exception:
        pass
    return []


async def _check_docker_service(service: str) -> bool:
    """Check if a Docker TTS service is running."""
    url = DOCKER_SERVICES.get(service)
    if not url:
        return False
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{url}/health")
            return resp.status_code == 200
    except Exception:
        return False


def _is_docker_voice(voice_id: str) -> bool:
    """Check if this is a Docker service voice ID."""
    return voice_id and (
        voice_id.startswith("coqui:") or
        voice_id.startswith("piper:") or
        voice_id.startswith("mms:")
    )


def _get_docker_service(voice_id: str) -> str:
    """Get the Docker service name from a voice ID."""
    if voice_id.startswith("coqui:"):
        return "coqui"
    elif voice_id.startswith("piper:"):
        return "piper"
    elif voice_id.startswith("mms:"):
        return "mms"
    return ""


class SpeakRequest(BaseModel):
    text: str
    language: Optional[str] = None
    voice: Optional[str] = None
    rate: Optional[int] = 200  # WPM


# ── HTML Frontend ────────────────────────────────────────────────────────────

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TTS Studio</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", sans-serif;
    background: #1a1a2e;
    color: #e0e0e0;
    min-height: 100vh;
    display: flex;
    justify-content: center;
    align-items: flex-start;
    padding: 40px 20px;
  }

  .container { width: 100%; max-width: 640px; }

  h1 {
    font-size: 28px;
    font-weight: 700;
    text-align: center;
    margin-bottom: 6px;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }

  .subtitle {
    text-align: center;
    color: #888;
    font-size: 14px;
    margin-bottom: 32px;
  }

  .card {
    background: #16213e;
    border-radius: 16px;
    padding: 28px;
    border: 1px solid #1a1a40;
    box-shadow: 0 8px 32px rgba(0,0,0,0.3);
  }

  .tip-banner {
    background: #1a1a40;
    border: 1px solid #2a2a6a;
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 20px;
    font-size: 13px;
    line-height: 1.5;
    color: #aaa;
  }
  .tip-banner strong { color: #667eea; }

  label {
    display: block;
    font-size: 13px;
    font-weight: 600;
    color: #aaa;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 6px;
  }

  textarea {
    width: 100%;
    min-height: 120px;
    padding: 12px;
    border-radius: 10px;
    border: 1px solid #2a2a5a;
    background: #0f0f23;
    color: #e0e0e0;
    font-size: 15px;
    font-family: inherit;
    resize: vertical;
    outline: none;
    transition: border-color 0.2s;
  }
  textarea:focus { border-color: #667eea; }

  .row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin-top: 20px;
  }

  select {
    width: 100%;
    padding: 10px 32px 10px 12px;
    border-radius: 10px;
    border: 1px solid #2a2a5a;
    background: #0f0f23;
    color: #e0e0e0;
    font-size: 14px;
    font-family: inherit;
    outline: none;
    transition: border-color 0.2s;
    appearance: none;
    -webkit-appearance: none;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='%23888' viewBox='0 0 16 16'%3E%3Cpath d='M8 11L3 6h10z'/%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 12px center;
  }
  select:focus { border-color: #667eea; }

  .slider-group { margin-top: 20px; }

  .slider-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
  }
  .slider-value {
    font-size: 13px;
    color: #667eea;
    font-weight: 600;
  }

  input[type=range] {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 6px;
    border-radius: 3px;
    background: #2a2a5a;
    border: none;
    padding: 0;
    cursor: pointer;
    outline: none;
  }
  input[type=range]::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #667eea;
    cursor: pointer;
    box-shadow: 0 2px 6px rgba(102,126,234,0.4);
  }

  .actions {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    margin-top: 24px;
  }

  button {
    padding: 12px 20px;
    border-radius: 10px;
    border: none;
    font-size: 15px;
    font-weight: 600;
    font-family: inherit;
    cursor: pointer;
    transition: opacity 0.2s, transform 0.1s;
  }
  button:active { transform: scale(0.98); }
  button:disabled { opacity: 0.5; cursor: not-allowed; }

  .btn-primary {
    background: linear-gradient(135deg, #667eea, #764ba2);
    color: #fff;
  }
  .btn-secondary {
    background: #2a2a5a;
    color: #ccc;
  }

  .audio-section {
    margin-top: 20px;
    display: none;
  }
  .audio-section.visible { display: block; }

  audio {
    width: 100%;
    margin-top: 8px;
    border-radius: 10px;
  }

  .status {
    text-align: center;
    margin-top: 16px;
    font-size: 13px;
    color: #888;
    min-height: 20px;
  }
  .status.error { color: #e74c3c; }
  .status.working { color: #667eea; }

  .spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    border: 2px solid #667eea;
    border-top-color: transparent;
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
    vertical-align: middle;
    margin-right: 6px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
<div class="container">
  <h1>TTS Studio</h1>
  <p class="subtitle">Generate speech with Apple, Edge, Coqui, Piper, and MMS</p>

  <div class="card">
    <div class="tip-banner" id="tipBanner">
      <strong>Multiple TTS Engines:</strong><br>
      &bull; <strong>[Premium/Enhanced]</strong> = Apple (offline, high quality)<br>
      &bull; <strong>[Edge]</strong> = Microsoft neural (online)<br>
      &bull; <strong>[Coqui]</strong> = XTTS v2 (Docker, multilingual)<br>
      &bull; <strong>[Piper]</strong> = Fast neural (Docker, offline)<br>
      &bull; <strong>[MMS]</strong> = Meta's 1000+ languages (Docker)<br>
      &bull; <strong>[Offline]</strong> = espeak-ng (basic)
    </div>

    <label for="text">Text</label>
    <textarea id="text" placeholder="Type or paste the text you want to convert to speech..."></textarea>

    <div class="row">
      <div>
        <label for="language">Language</label>
        <select id="language">
          <option value="">All languages</option>
        </select>
      </div>
      <div>
        <label for="voice">Voice</label>
        <select id="voice">
          <option value="">Default</option>
        </select>
      </div>
    </div>

    <div class="slider-group">
      <div class="slider-header">
        <label for="rate" style="margin-bottom:0">Speed</label>
        <span class="slider-value" id="rateValue">0%</span>
      </div>
      <input type="range" id="rate" min="-50" max="100" value="0" step="10">
    </div>

    <div class="actions">
      <button class="btn-secondary" id="previewBtn" onclick="preview()">Preview</button>
      <button class="btn-primary" id="generateBtn" onclick="generate()">Generate Audio</button>
    </div>

    <div class="status" id="status"></div>

    <div class="audio-section" id="audioSection">
      <label>Result</label>
      <audio id="audioPlayer" controls></audio>
    </div>
  </div>
</div>

<script>
  let allVoices = [];

  async function loadVoices() {
    try {
      const res = await fetch("/voices");
      const data = await res.json();
      allVoices = data.voices;

      // Populate language dropdown with unique language codes
      const langs = new Map();
      for (const v of allVoices) {
        const code = v.language.split("-")[0];
        if (!langs.has(code)) langs.set(code, v.language);
      }
      const langSelect = document.getElementById("language");
      for (const [code, full] of [...langs.entries()].sort()) {
        const opt = document.createElement("option");
        opt.value = code;
        opt.textContent = full + " (" + code + ")";
        langSelect.appendChild(opt);
      }

      populateVoices();
    } catch (e) {
      setStatus("Failed to load voices", true);
    }
  }

  function populateVoices() {
    const langFilter = document.getElementById("language").value;
    const voiceSelect = document.getElementById("voice");
    voiceSelect.innerHTML = '<option value="">Default</option>';

    let filtered = allVoices;
    if (langFilter) {
      filtered = allVoices.filter(v =>
        v.language.toLowerCase().startsWith(langFilter.toLowerCase())
      );
    }

    for (const v of filtered) {
      const opt = document.createElement("option");
      opt.value = v.id;
      let label = v.name + " (" + v.language + ")";
      if (v.engine === "edge") label += " [Edge]";
      else if (v.engine === "coqui") label += " [Coqui]";
      else if (v.engine === "piper") label += " [Piper]";
      else if (v.engine === "mms") label += " [MMS]";
      else if (v.engine === "espeak") label += " [Offline]";
      else if (v.quality_value === 3) label += " [Premium]";
      else if (v.quality_value === 2) label += " [Enhanced]";
      opt.textContent = label;
      voiceSelect.appendChild(opt);
    }
  }

  document.getElementById("language").addEventListener("change", populateVoices);
  document.getElementById("rate").addEventListener("input", (e) => {
    const val = parseInt(e.target.value);
    document.getElementById("rateValue").textContent = (val >= 0 ? "+" : "") + val + "%";
  });

  function getPayload() {
    const text = document.getElementById("text").value.trim();
    if (!text) { setStatus("Please enter some text", true); return null; }
    return {
      text,
      voice: document.getElementById("voice").value || null,
      language: document.getElementById("language").value || null,
      rate: parseInt(document.getElementById("rate").value),
    };
  }

  function setStatus(msg, isError = false, isWorking = false) {
    const el = document.getElementById("status");
    el.className = "status" + (isError ? " error" : "") + (isWorking ? " working" : "");
    el.innerHTML = msg;
  }

  async function preview() {
    const payload = getPayload();
    if (!payload) return;
    const btn = document.getElementById("previewBtn");
    btn.disabled = true;
    setStatus('<span class="spinner"></span>Playing on server...', false, true);
    try {
      const res = await fetch("/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error("Request failed");
      setStatus("Playing on server speakers");
    } catch (e) {
      setStatus("Preview failed: " + e.message, true);
    } finally {
      btn.disabled = false;
    }
  }

  async function generate() {
    const payload = getPayload();
    if (!payload) return;
    const btn = document.getElementById("generateBtn");
    btn.disabled = true;
    setStatus('<span class="spinner"></span>Generating audio...', false, true);
    try {
      const res = await fetch("/synthesize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Generation failed");
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const audioSection = document.getElementById("audioSection");
      const player = document.getElementById("audioPlayer");
      if (player.dataset.blobUrl) URL.revokeObjectURL(player.dataset.blobUrl);
      player.src = url;
      player.dataset.blobUrl = url;
      audioSection.classList.add("visible");
      player.play();
      setStatus("Audio ready");
    } catch (e) {
      setStatus("Generation failed: " + e.message, true);
    } finally {
      btn.disabled = false;
    }
  }

  loadVoices();
</script>
</body>
</html>"""


# ── API Endpoints ────────────────────────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE


@app.get("/voices")
async def list_voices():
    """List all available voices from Apple + Edge TTS."""
    result = []

    # Apple voices
    for v in AVSpeechSynthesisVoice.speechVoices():
        quality = int(v.quality())
        result.append({
            "id": str(v.identifier()),
            "name": str(v.name()),
            "language": str(v.language()),
            "quality": QUALITY_LABELS.get(quality, "Default"),
            "quality_value": quality,
            "engine": "apple",
        })

    # Edge TTS voices (online)
    try:
        edge_voices = await _get_edge_voices()
        for v in edge_voices:
            short_name = v["ShortName"]
            locale = v["Locale"]
            name = v.get("FriendlyName", short_name)
            if " - " in name:
                name = name.split(" - ")[0]
            gender = v.get("Gender", "")
            if gender:
                name = f"{name} ({gender})"

            result.append({
                "id": f"edge:{short_name}",
                "name": name,
                "language": locale,
                "quality": "Neural",
                "quality_value": 2,
                "engine": "edge",
            })
    except Exception:
        pass  # Edge voices unavailable (offline)

    # espeak-ng voices (offline)
    try:
        espeak_voices = _get_espeak_voices()
        seen_langs = set()
        for v in espeak_voices:
            lang = v["lang"]
            name = v["name"]
            # Only add one espeak voice per language to avoid clutter
            if lang in seen_langs:
                continue
            seen_langs.add(lang)

            result.append({
                "id": f"espeak:{lang}",
                "name": f"{name} (espeak)",
                "language": lang,
                "quality": "Basic",
                "quality_value": 0,
                "engine": "espeak",
            })
    except Exception:
        pass

    # Docker service voices (Coqui, Piper, MMS)
    for service in ["coqui", "piper", "mms"]:
        try:
            docker_voices = await _get_docker_voices(service)
            for v in docker_voices:
                result.append({
                    "id": v["id"],
                    "name": v["name"],
                    "language": v["language"],
                    "quality": "Neural",
                    "quality_value": 2,
                    "engine": service,
                })
        except Exception:
            pass

    # Sort: Premium first, then Enhanced/Neural, then Default, then espeak
    result.sort(key=lambda x: (-x["quality_value"], x["name"]))
    return {"voices": result}


@app.post("/speak")
async def speak(req: SpeakRequest):
    """Play speech through server speakers (real-time preview)."""
    global _current_process
    _init_voice_map()

    if _current_process and _current_process.poll() is None:
        _current_process.terminate()

    if _is_docker_voice(req.voice):
        # Docker service (Coqui, Piper, MMS)
        service = _get_docker_service(req.voice)
        url = DOCKER_SERVICES.get(service)
        if url:
            wav_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
                    resp = await client.post(
                        f"{url}/synthesize",
                        json={"text": req.text, "voice": req.voice}
                    )
                    if resp.status_code == 200:
                        with open(wav_path, "wb") as f:
                            f.write(resp.content)
                        _current_process = subprocess.Popen(["afplay", wav_path])
            except Exception as e:
                return {"status": "error", "error": str(e)}
    elif _is_edge_voice(req.voice):
        # Edge TTS: generate to temp file then play with afplay
        edge_voice = _get_edge_voice_id(req.voice)
        mp3_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.mp3")

        rate_str = f"{req.rate:+d}%" if req.rate else "+0%"
        communicate = edge_tts.Communicate(req.text, edge_voice, rate=rate_str)
        await communicate.save(mp3_path)

        _current_process = subprocess.Popen(["afplay", mp3_path])
    elif _is_espeak_voice(req.voice):
        # espeak-ng (offline)
        espeak_voice = _get_espeak_voice_id(req.voice)
        wav_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")
        # Speed: espeak default is 175, range roughly 80-450
        speed = 175 + int(175 * req.rate / 100) if req.rate else 175
        subprocess.run(
            ["espeak-ng", "-v", espeak_voice, "-s", str(speed), "-w", wav_path, req.text],
            capture_output=True
        )
        _current_process = subprocess.Popen(["afplay", wav_path])
    else:
        # Apple TTS
        cmd = ["say"]
        if req.voice:
            voice_name = _voice_id_to_name.get(req.voice, req.voice)
            cmd.extend(["-v", voice_name])
        if req.rate:
            # Convert percentage to WPM adjustment (base ~175-200 WPM)
            wpm = 175 + int(175 * req.rate / 100)
            cmd.extend(["-r", str(wpm)])
        cmd.append(req.text)

        _current_process = subprocess.Popen(cmd)

    return {"status": "speaking", "voice": req.voice, "rate": req.rate}


@app.post("/synthesize")
async def synthesize(req: SpeakRequest):
    """Generate an audio file and return it for download/playback."""
    global _current_process
    _init_voice_map()

    if _current_process and _current_process.poll() is None:
        _current_process.terminate()

    if _is_docker_voice(req.voice):
        # Docker service (Coqui, Piper, MMS)
        service = _get_docker_service(req.voice)
        url = DOCKER_SERVICES.get(service)
        if not url:
            return {"detail": f"Unknown Docker service: {service}"}

        wav_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{url}/synthesize",
                    json={"text": req.text, "voice": req.voice}
                )
                if resp.status_code == 200:
                    with open(wav_path, "wb") as f:
                        f.write(resp.content)
                    return FileResponse(wav_path, media_type="audio/wav", filename="speech.wav")
                else:
                    error = resp.json().get("error", "Unknown error")
                    return {"detail": f"{service} error: {error}"}
        except Exception as e:
            return {"detail": f"{service} error: {str(e)}"}
    elif _is_edge_voice(req.voice):
        # Edge TTS: generates MP3 directly
        edge_voice = _get_edge_voice_id(req.voice)
        mp3_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.mp3")

        rate_str = f"{req.rate:+d}%" if req.rate else "+0%"
        communicate = edge_tts.Communicate(req.text, edge_voice, rate=rate_str)
        await communicate.save(mp3_path)

        if not os.path.exists(mp3_path):
            return {"detail": "Failed to generate audio"}

        return FileResponse(mp3_path, media_type="audio/mpeg", filename="speech.mp3")
    elif _is_espeak_voice(req.voice):
        # espeak-ng (offline)
        espeak_voice = _get_espeak_voice_id(req.voice)
        wav_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")
        speed = 175 + int(175 * req.rate / 100) if req.rate else 175
        proc = subprocess.run(
            ["espeak-ng", "-v", espeak_voice, "-s", str(speed), "-w", wav_path, req.text],
            capture_output=True, text=True
        )
        if proc.returncode != 0:
            return {"detail": f"espeak-ng failed: {proc.stderr}"}
        if not os.path.exists(wav_path):
            return {"detail": "Failed to generate audio"}
        return FileResponse(wav_path, media_type="audio/wav", filename="speech.wav")
    else:
        # Apple TTS
        aiff_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.aiff")
        wav_path = aiff_path.replace(".aiff", ".wav")

        cmd = ["say"]
        if req.voice:
            voice_name = _voice_id_to_name.get(req.voice, req.voice)
            cmd.extend(["-v", voice_name])
        if req.rate:
            wpm = 175 + int(175 * req.rate / 100)
            cmd.extend(["-r", str(wpm)])
        cmd.extend(["-o", aiff_path, "--", req.text])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            return {"detail": f"Synthesis failed: {proc.stderr}"}

        if not os.path.exists(aiff_path):
            return {"detail": "Failed to generate audio file"}

        # Convert AIFF → WAV for browser compatibility
        try:
            subprocess.run(
                ["afconvert", "-f", "WAVE", "-d", "LEI16", aiff_path, wav_path],
                check=True,
                capture_output=True,
            )
            os.remove(aiff_path)
            return FileResponse(wav_path, media_type="audio/wav", filename="speech.wav")
        except subprocess.CalledProcessError:
            return FileResponse(aiff_path, media_type="audio/aiff", filename="speech.aiff")
