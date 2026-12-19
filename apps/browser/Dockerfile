FROM mcr.microsoft.com/playwright/python:v1.55.0-noble

USER root
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      xvfb x11vnc novnc websockify fluxbox supervisor socat curl \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --ignore-installed typing_extensions fastapi uvicorn httpx pydantic playwright==1.55.0

WORKDIR /app
COPY supervisord.conf /etc/supervisor/conf.d/kural.conf
COPY start-chromium.sh /usr/local/bin/start-chromium.sh
COPY control /app/control
RUN chmod +x /usr/local/bin/start-chromium.sh \
    && mkdir -p /profile

ENV DISPLAY=:99
EXPOSE 6080 7100 9223
CMD ["supervisord", "-c", "/etc/supervisor/conf.d/kural.conf"]
