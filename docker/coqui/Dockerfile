FROM python:3.11-slim

# Accept Coqui TOS automatically (for non-commercial use under CPML license)
ENV COQUI_TOS_AGREED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng libsndfile1 ffmpeg \
    build-essential gcc g++ rustc cargo curl && \
    rm -rf /var/lib/apt/lists/*

# Install TTS with all build dependencies available
RUN pip install --no-cache-dir flask gunicorn
# Pin transformers to compatible version before installing TTS
RUN pip install --no-cache-dir transformers==4.40.0
RUN pip install --no-cache-dir TTS

WORKDIR /app
COPY server.py .

EXPOSE 5001
CMD ["gunicorn", "-b", "0.0.0.0:5001", "-w", "1", "--timeout", "120", "server:app"]
