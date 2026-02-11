FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    git espeak-ng libsndfile1 ffmpeg build-essential && \
    rm -rf /var/lib/apt/lists/*

# Install PyTorch CPU and fairseq
RUN pip install --no-cache-dir torch torchaudio --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir flask gunicorn scipy

# Install transformers for MMS TTS
RUN pip install --no-cache-dir transformers

# Download MMS TTS models for select languages
RUN mkdir -p /models

WORKDIR /app
COPY server.py .

EXPOSE 5003
CMD ["gunicorn", "-b", "0.0.0.0:5003", "-w", "1", "--timeout", "300", "server:app"]
