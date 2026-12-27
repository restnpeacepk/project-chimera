FROM python:3.10-slim
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-cache the default ChromaDB embedding model (all-MiniLM-L6-v2)
# This prevents the container from trying to download it to read-only /root/.cache at runtime
RUN python -c "from chromadb.utils import embedding_functions; embedding_functions.DefaultEmbeddingFunction()(['warmup'])"

# Copy source code
ENV PREFECT_HOME=/tmp/.prefect
ENV PREFECT_LOCAL_STORAGE_PATH=/tmp
ENV CACHE_BUST=9
COPY chimera_backend ./chimera_backend
COPY main.py .

# Set Python path
ENV PYTHONPATH=/app

# Expose port 8080 for Cloud Run
EXPOSE 8080

CMD ["python", "main.py"]
