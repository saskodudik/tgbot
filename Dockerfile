FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir supervisor

COPY . ./

RUN mkdir -p /app/data /app/webapp/static/uploads

EXPOSE 5000

VOLUME ["/app/data", "/app/webapp/static/uploads"]

COPY docker/supervisord.conf /etc/supervisord.conf

CMD ["supervisord", "-c", "/etc/supervisord.conf"]
