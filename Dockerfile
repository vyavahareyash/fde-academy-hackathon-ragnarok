# Packs your assistant and LaneSure's data into one container for Google Cloud Run or any container host.
FROM python:3.12-slim
# Tesseract reads scanned pages. Remove it if you use a vision model instead.
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY app/requirements.txt app/requirements.txt
RUN pip install --no-cache-dir -r app/requirements.txt
# the embedding model is baked into the image so startup needs no network (64 MB)
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='app/cache/fastembed')"
# the reranker too (80 MB): recall@5 77% -> 85% (eval/recall.py)
RUN python -c "from fastembed.rerank.cross_encoder import TextCrossEncoder; TextCrossEncoder('Xenova/ms-marco-MiniLM-L-6-v2', cache_dir='app/cache/fastembed')"
COPY . .
# Set your keys and LLM_CHAIN as secrets or environment variables on your host, never in this file.
# Gemini first, Experiential Labs (same model) as its fallback: with Groq first a run hit 115 rate limits (DECISIONS.md)
ENV LLM_CHAIN="https://generativelanguage.googleapis.com/v1beta/openai/|gemini-3.5-flash-lite|GEMINI_API_KEY,https://api.experientiallabs.ai/v1|gemini-3.5-flash-lite|EXPERIENTIALLABS_API_KEY,https://api.groq.com/openai/v1|openai/gpt-oss-20b|GROQ_API_KEY,https://openrouter.ai/api/v1|google/gemma-4-31b-it:free|OPENROUTER_API_KEY"
CMD ["python", "app/app.py"]
