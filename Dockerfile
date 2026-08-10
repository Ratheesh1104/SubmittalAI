FROM python:3.12-slim

# libgl1/libglib2.0-0: needed by PyMuPDF's rendering backend.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

COPY requirements.txt .
# torch is a transitive dep of sentence-transformers. Installing it first
# from the CPU-only index keeps pip from resolving the default CUDA build
# (several GB of nvidia-*/cuda-toolkit wheels this container can never use).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

COPY app/ /srv/app/

ENV SUBMITTAL_DATA_DIR=/state/data \
    SUBMITTAL_CHROMA_PATH=/state/chroma_db \
    SUBMITTAL_SQLITE_PATH=/state/submittal_review.db

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--app-dir", "app", "--host", "0.0.0.0", "--port", "8000"]
