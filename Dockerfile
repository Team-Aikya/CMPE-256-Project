# AquaWatch: one image, two entry points (Streamlit UI on 8501, REST API on 8000).
#   docker build -t aquawatch .
#   docker run -p 8501:8501 aquawatch                                   # UI
#   docker run -p 8000:8000 -e SERVICE=api aquawatch                   # API (honors $PORT too)
# Optional: mount trained P4 weights with  -v "$PWD/p4/weights:/app/p4/weights:ro"
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 ffmpeg && rm -rf /var/lib/apt/lists/*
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
ENV SERVICE=ui
HEALTHCHECK --start-period=20s CMD python -c "import os,urllib.request as u; p=os.environ.get('PORT') or ('8000' if os.environ.get('SERVICE')=='api' else '8501'); u.urlopen('http://localhost:%s/%s' % (p, 'health' if os.environ.get('SERVICE')=='api' else '_stcore/health'))" || exit 1
CMD ["sh", "deploy/entrypoint.sh"]
