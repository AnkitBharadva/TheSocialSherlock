# ═══════════════════════════════════════════════════════════════════════════════
# OSINT Pipeline — Dockerfile
# Base: Playwright (with Chromium)
# ═══════════════════════════════════════════════════════════════════════════════

FROM mcr.microsoft.com/playwright/python:v1.49.1-noble

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    # Network intelligence tools
    iputils-ping \
    dnsutils \
    whois \
    # OCR (Tesseract fallback)
    tesseract-ocr \
    tesseract-ocr-eng \
    libtesseract-dev \
    # Video/Audio processing
    ffmpeg \
    # Media downloading
    wget \
    curl \
    # Security
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir yt-dlp

# Install Playwright browsers (in case the base image needs updates)
RUN playwright install chromium && playwright install-deps chromium

# Create non-root user for security
RUN groupadd -r osint && useradd -r -g osint -d /app -s /bin/bash osint

# Copy application code
COPY . .

# Ensure output directory exists and is owned by osint
RUN mkdir -p output && chown -R osint:osint /app

# Switch to non-root user
USER osint

# Expose FastAPI port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default: run the FastAPI application
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]