FROM python:3.12-slim

RUN groupadd -g 1000 voice && useradd -u 1000 -g 1000 -m voice

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY voice/ voice/

USER 1000:1000

EXPOSE 8002

CMD ["python", "-m", "voice"]
