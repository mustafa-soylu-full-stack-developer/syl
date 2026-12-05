FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PORT=8080 \
    SYL_AMBAR_DIR=/tmp/syl-demo

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY . ./
RUN useradd --system --uid 10001 syl \
    && mkdir -p /tmp/syl-demo \
    && chown -R syl:syl /tmp/syl-demo

USER syl
EXPOSE 8080

CMD ["python", "syl_motor.py", "ornek_cms/anasayfa.syl", "--host", "0.0.0.0", "--no-browser"]
