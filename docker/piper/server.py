import os
import uuid
import tempfile
import wave
from flask import Flask, request, jsonify, send_file

app = Flask(__name__)
OUTPUT_DIR = tempfile.mkdtemp(prefix="piper_")
MODELS_DIR = "/models"

# Available models - key is the voice ID suffix after "piper:"
MODELS = {
    # Persian
    "fa_IR-amir": {"file": "fa_IR-amir-medium.onnx", "name": "Amir", "lang": "fa-IR", "gender": "Male"},
    # English
    "en_US-lessac": {"file": "en_US-lessac-medium.onnx", "name": "Lessac", "lang": "en-US", "gender": "Female"},
    # German voices
    "de_DE-thorsten": {"file": "de_DE-thorsten-medium.onnx", "name": "Thorsten", "lang": "de-DE", "gender": "Male"},
    "de_DE-thorsten_emotional": {"file": "de_DE-thorsten_emotional-medium.onnx", "name": "Thorsten Emotional", "lang": "de-DE", "gender": "Male"},
    "de_DE-eva_k": {"file": "de_DE-eva_k-x_low.onnx", "name": "Eva K", "lang": "de-DE", "gender": "Female"},
    "de_DE-karlsson": {"file": "de_DE-karlsson-low.onnx", "name": "Karlsson", "lang": "de-DE", "gender": "Male"},
    "de_DE-kerstin": {"file": "de_DE-kerstin-low.onnx", "name": "Kerstin", "lang": "de-DE", "gender": "Female"},
    "de_DE-ramona": {"file": "de_DE-ramona-low.onnx", "name": "Ramona", "lang": "de-DE", "gender": "Female"},
    "de_DE-pavoque": {"file": "de_DE-pavoque-low.onnx", "name": "Pavoque", "lang": "de-DE", "gender": "Male"},
}

# Cache loaded voices
_voices = {}


def get_voice(voice_key):
    global _voices
    if voice_key not in _voices:
        from piper import PiperVoice
        model_path = os.path.join(MODELS_DIR, MODELS[voice_key]["file"])
        _voices[voice_key] = PiperVoice.load(model_path)
    return _voices[voice_key]


@app.route("/health")
def health():
    return jsonify({"status": "ok", "engine": "piper"})


@app.route("/voices", methods=["GET"])
def list_voices():
    """List available Piper voices."""
    voices = []
    for voice_key, info in MODELS.items():
        gender = info.get("gender", "")
        name = f"{info['name']} ({gender})" if gender else info['name']
        voices.append({
            "id": f"piper:{voice_key}",
            "name": f"{name} (Piper)",
            "language": info["lang"],
            "engine": "piper"
        })
    return jsonify({"voices": voices})


@app.route("/synthesize", methods=["POST"])
def synthesize():
    """Generate speech from text."""
    data = request.json
    text = data.get("text", "")
    voice_id = data.get("voice", "piper:en_US-lessac")

    # Extract voice key from voice ID
    if voice_id.startswith("piper:"):
        voice_key = voice_id[6:]
    else:
        voice_key = voice_id

    # Find the voice
    if voice_key not in MODELS:
        # Try to find by language prefix (backwards compatibility)
        voice_key_normalized = voice_key.replace("-", "_")
        for model_key in MODELS:
            if model_key.startswith(voice_key_normalized):
                voice_key = model_key
                break

    if voice_key not in MODELS:
        return jsonify({"error": f"Voice {voice_id} not available"}), 400

    if not text:
        return jsonify({"error": "No text provided"}), 400

    try:
        voice = get_voice(voice_key)
        output_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")

        # Collect audio chunks from synthesize
        audio_bytes = b""
        sample_rate = 22050  # Default
        for audio_chunk in voice.synthesize(text):
            audio_bytes += audio_chunk.audio_int16_bytes
            sample_rate = audio_chunk.sample_rate

        # Write WAV file with proper headers
        with wave.open(output_path, "wb") as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio_bytes)

        return send_file(output_path, mimetype="audio/wav", as_attachment=True,
                        download_name="speech.wav")
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)
