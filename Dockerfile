# AquaWatch: one image, two entry points (Streamlit UI on 8501, REST API on 8000).
#   docker build -t aquawatch .
#   docker run -p 8501:8501 aquawatch                                   # UI
#   docker run -p 8000:8000 aquawatch uvicorn api.server:app --host 0.0.0.0 --port 8000   # API
# Optional: mount trained P4 weights with  -v "$PWD/p4/weights:/app/p4/weights:ro"
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app

COPY requirements.txt ./
COPY p1/requirements.txt p1/
COPY p2/requirements.txt p2/
COPY p3/requirements.txt p3/
COPY p4/requirements.txt p4/
COPY api/requirements.txt api/
RUN pip install -r requirements.txt -r p1/requirements.txt -r p2/requirements.txt \
    -r p3/requirements.txt -r p4/requirements.txt -r api/requirements.txt

COPY . .
RUN useradd -m app && mkdir -p data && chown -R app /app
USER app

EXPOSE 8501 8000
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8501/_stcore/health')" || exit 1
CMD ["streamlit", "run", "p1/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
