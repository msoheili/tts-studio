import os
import uuid
import tempfile
from flask import Flask, request, jsonify, send_file

app = Flask(__name__)
OUTPUT_DIR = tempfile.mkdtemp(prefix="coqui_")

# Lazy load TTS to avoid startup delay
_tts = {}


# Use lighter single-speaker models (no multilingual XTTS due to memory)
MODELS = {
    # English
    "en-ljspeech": {"model": "tts_models/en/ljspeech/tacotron2-DDC", "name": "LJSpeech", "lang": "en-US"},
    "en-vctk": {"model": "tts_models/en/vctk/vits", "name": "VCTK Multi-speaker", "lang": "en-GB"},
    # German - multiple voices
    "de-thorsten": {"model": "tts_models/de/thorsten/tacotron2-DDC", "name": "Thorsten", "lang": "de-DE"},
    "de-thorsten-vits": {"model": "tts_models/de/thorsten/vits", "name": "Thorsten VITS", "lang": "de-DE"},
    "de-css10": {"model": "tts_models/de/css10/vits-neon", "name": "CSS10 Neon", "lang": "de-DE"},
    # French
    "fr-mai": {"model": "tts_models/fr/mai/tacotron2-DDC", "name": "Mai", "lang": "fr-FR"},
    "fr-css10": {"model": "tts_models/fr/css10/vits", "name": "CSS10", "lang": "fr-FR"},
}

def get_tts(voice_key):
    global _tts
    if voice_key not in _tts:
        from TTS.api import TTS
        model_info = MODELS.get(voice_key, MODELS["en-ljspeech"])
        _tts[voice_key] = TTS(model_info["model"], gpu=False)
    return _tts[voice_key]


@app.route("/health")
def health():
    return jsonify({"status": "ok", "engine": "coqui"})


@app.route("/voices", methods=["GET"])
def list_voices():
    """List available Coqui TTS models."""
    voices = []
    for voice_key, info in MODELS.items():
        voices.append({
            "id": f"coqui:{voice_key}",
            "name": f"{info['name']} (Coqui)",
            "language": info["lang"],
            "engine": "coqui"
        })
    return jsonify({"voices": voices})


@app.route("/synthesize", methods=["POST"])
def synthesize():
    """Generate speech from text."""
    data = request.json
    text = data.get("text", "")
    voice_id = data.get("voice", "coqui:en-ljspeech")

    # Extract voice key from voice ID
    if voice_id.startswith("coqui:"):
        voice_key = voice_id.split(":", 1)[1]
    else:
        voice_key = voice_id

    if voice_key not in MODELS:
        # Backwards compatibility: map old short codes
        old_map = {"en": "en-ljspeech", "de": "de-thorsten", "fr": "fr-mai"}
        voice_key = old_map.get(voice_key, "en-ljspeech")

    if not text:
        return jsonify({"error": "No text provided"}), 400

    try:
        tts = get_tts(voice_key)
        output_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")

        tts.tts_to_file(text=text, file_path=output_path)

        return send_file(output_path, mimetype="audio/wav", as_attachment=True,
                        download_name="speech.wav")
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
