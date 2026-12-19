FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY templates ./templates

RUN useradd --create-home promoseek && mkdir /data && chown promoseek /data
USER promoseek
ENV PROMOSEEK_DATA_DIR=/data PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8888
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8888"]
