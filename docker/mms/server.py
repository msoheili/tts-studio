import os
import uuid
import tempfile
import torch
import scipy.io.wavfile as wavfile
from flask import Flask, request, jsonify, send_file

app = Flask(__name__)
OUTPUT_DIR = tempfile.mkdtemp(prefix="mms_")

# Lazy load models
_models = {}

# MMS TTS supported languages (subset - full list has 1000+)
SUPPORTED_LANGS = {
    "fas": "Persian",
    "eng": "English",
    "deu": "German",
    "fra": "French",
    "spa": "Spanish",
    "ara": "Arabic",
    "rus": "Russian",
    "zho": "Chinese",
    "jpn": "Japanese",
    "kor": "Korean",
    "tur": "Turkish",
    "por": "Portuguese",
    "ita": "Italian",
    "nld": "Dutch",
    "pol": "Polish",
    "hin": "Hindi",
}

# Map common codes to ISO 639-3
LANG_MAP = {
    "fa": "fas", "fa-IR": "fas", "persian": "fas",
    "en": "eng", "en-US": "eng", "en-GB": "eng", "english": "eng",
    "de": "deu", "de-DE": "deu", "german": "deu",
    "fr": "fra", "fr-FR": "fra", "french": "fra",
    "es": "spa", "es-ES": "spa", "spanish": "spa",
    "ar": "ara", "arabic": "ara",
    "ru": "rus", "russian": "rus",
    "zh": "zho", "zh-CN": "zho", "chinese": "zho",
    "ja": "jpn", "japanese": "jpn",
    "ko": "kor", "korean": "kor",
    "tr": "tur", "turkish": "tur",
    "pt": "por", "pt-BR": "por", "portuguese": "por",
    "it": "ita", "italian": "ita",
    "nl": "nld", "dutch": "nld",
    "pl": "pol", "polish": "pol",
    "hi": "hin", "hindi": "hin",
}


def get_model(lang_code):
    """Load MMS TTS model for a language."""
    global _models

    # Normalize language code
    if lang_code in LANG_MAP:
        lang_code = LANG_MAP[lang_code]

    if lang_code not in SUPPORTED_LANGS:
        raise ValueError(f"Language {lang_code} not supported")

    if lang_code not in _models:
        from transformers import VitsModel, AutoTokenizer
        model_name = f"facebook/mms-tts-{lang_code}"
        _models[lang_code] = {
            "model": VitsModel.from_pretrained(model_name),
            "tokenizer": AutoTokenizer.from_pretrained(model_name)
        }

    return _models[lang_code]


@app.route("/health")
def health():
    return jsonify({"status": "ok", "engine": "mms"})


# Map ISO 639-3 to locale codes for UI display
LOCALE_MAP = {
    "fas": "fa-IR", "eng": "en-US", "deu": "de-DE", "fra": "fr-FR",
    "spa": "es-ES", "ara": "ar", "rus": "ru-RU", "zho": "zh-CN",
    "jpn": "ja-JP", "kor": "ko-KR", "tur": "tr-TR", "por": "pt-BR",
    "ita": "it-IT", "nld": "nl-NL", "pol": "pl-PL", "hin": "hi-IN",
}

@app.route("/voices", methods=["GET"])
def list_voices():
    """List available MMS TTS languages."""
    voices = []
    for code, name in SUPPORTED_LANGS.items():
        locale = LOCALE_MAP.get(code, code)
        voices.append({
            "id": f"mms:{code}",
            "name": f"{name} (MMS)",
            "language": locale,
            "engine": "mms"
        })
    return jsonify({"voices": voices})


@app.route("/synthesize", methods=["POST"])
def synthesize():
    """Generate speech from text using MMS TTS."""
    data = request.json
    text = data.get("text", "")
    voice_id = data.get("voice", "eng")

    # Extract language from voice ID
    if voice_id.startswith("mms:"):
        voice_id = voice_id[4:]

    if not text:
        return jsonify({"error": "No text provided"}), 400

    try:
        model_data = get_model(voice_id)
        model = model_data["model"]
        tokenizer = model_data["tokenizer"]

        inputs = tokenizer(text, return_tensors="pt")

        with torch.no_grad():
            output = model(**inputs).waveform

        # Convert to numpy and save as WAV
        waveform = output.squeeze().cpu().numpy()
        output_path = os.path.join(OUTPUT_DIR, f"{uuid.uuid4()}.wav")
        wavfile.write(output_path, rate=model.config.sampling_rate, data=waveform)

        return send_file(output_path, mimetype="audio/wav", as_attachment=True,
                        download_name="speech.wav")
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003)
