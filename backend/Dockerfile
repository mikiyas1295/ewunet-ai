FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
# INSTALL_ML=false builds a much smaller image for testing the stack without the AI libraries (models stay off).
ARG INSTALL_ML=true
COPY requirements.txt requirements-ml.txt ./
RUN pip install -r requirements.txt \
 && if [ "$INSTALL_ML" = "true" ]; then \
      pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu && pip install timm segmentation-models-pytorch requests \
      && pip install --no-deps facenet-pytorch; \ 
    fi
COPY . .
RUN useradd -r -u 10001 ewunet && mkdir -p /data/uploads && chown -R ewunet /data /app
USER ewunet
EXPOSE 8000
# ONE worker on purpose: jobs run in an in-process thread and rate-limit counters are per process.
# --proxy-headers lets the app see the real client IP from nginx (the API is not published to the internet).
CMD ["sh","-c","alembic upgrade head && uvicorn app.main:get_app --factory --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
