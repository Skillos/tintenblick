FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends fonts-inter fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
WORKDIR /app
COPY app/ /app/
# Matplotlib-Schriftcache beim Bauen anlegen, damit der erste Aufruf schnell ist
RUN python -c "import matplotlib.font_manager as f; f._load_fontmanager(try_read_cache=False)"
ENV PYTHONUNBUFFERED=1
EXPOSE 8088
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8088/health')"
CMD ["python", "main.py"]
