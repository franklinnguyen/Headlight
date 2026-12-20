FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/ scripts/
ENV PYTHONUNBUFFERED=1
CMD ["python", "scripts/collect_status.py"]