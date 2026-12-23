FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY main.py ./main.py
COPY teris ./teris
COPY data ./data
COPY config ./config

RUN addgroup --system --gid 10001 teris \
    && adduser --system --uid 10001 --ingroup teris teris \
    && chown -R teris:teris /app
USER 10001:10001

ENTRYPOINT ["python", "main.py"]
CMD ["demo"]
