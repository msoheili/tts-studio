FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng libespeak-ng1 curl && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir piper-tts flask gunicorn

# Download Persian voice model
RUN mkdir -p /models && \
    curl -L -o /models/fa_IR-amir-medium.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/fa/fa_IR/amir/medium/fa_IR-amir-medium.onnx?download=true" && \
    curl -L -o /models/fa_IR-amir-medium.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/fa/fa_IR/amir/medium/fa_IR-amir-medium.onnx.json?download=true"

# Download English voice model
RUN curl -L -o /models/en_US-lessac-medium.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx?download=true" && \
    curl -L -o /models/en_US-lessac-medium.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json?download=true"

# Download German voice models
RUN curl -L -o /models/de_DE-thorsten-medium.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx?download=true" && \
    curl -L -o /models/de_DE-thorsten-medium.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx.json?download=true"

# German - Thorsten Emotional
RUN curl -L -o /models/de_DE-thorsten_emotional-medium.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten_emotional/medium/de_DE-thorsten_emotional-medium.onnx?download=true" && \
    curl -L -o /models/de_DE-thorsten_emotional-medium.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/thorsten_emotional/medium/de_DE-thorsten_emotional-medium.onnx.json?download=true"

# German - Eva K (female)
RUN curl -L -o /models/de_DE-eva_k-x_low.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/eva_k/x_low/de_DE-eva_k-x_low.onnx?download=true" && \
    curl -L -o /models/de_DE-eva_k-x_low.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/eva_k/x_low/de_DE-eva_k-x_low.onnx.json?download=true"

# German - Karlsson (male)
RUN curl -L -o /models/de_DE-karlsson-low.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/karlsson/low/de_DE-karlsson-low.onnx?download=true" && \
    curl -L -o /models/de_DE-karlsson-low.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/karlsson/low/de_DE-karlsson-low.onnx.json?download=true"

# German - Kerstin (female)
RUN curl -L -o /models/de_DE-kerstin-low.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/kerstin/low/de_DE-kerstin-low.onnx?download=true" && \
    curl -L -o /models/de_DE-kerstin-low.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/kerstin/low/de_DE-kerstin-low.onnx.json?download=true"

# German - Ramona (female)
RUN curl -L -o /models/de_DE-ramona-low.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/ramona/low/de_DE-ramona-low.onnx?download=true" && \
    curl -L -o /models/de_DE-ramona-low.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/ramona/low/de_DE-ramona-low.onnx.json?download=true"

# German - Pavoque (male)
RUN curl -L -o /models/de_DE-pavoque-low.onnx \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/pavoque/low/de_DE-pavoque-low.onnx?download=true" && \
    curl -L -o /models/de_DE-pavoque-low.onnx.json \
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/pavoque/low/de_DE-pavoque-low.onnx.json?download=true"

WORKDIR /app
COPY server.py .

EXPOSE 5002
CMD ["gunicorn", "-b", "0.0.0.0:5002", "-w", "1", "--timeout", "120", "server:app"]
