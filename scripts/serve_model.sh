#!/usr/bin/env bash
# Serves one of the benchmark models with llama.cpp's llama-server on 127.0.0.1:8082
# (OpenAI-compatible API), CPU only (3 threads by default), 4 parallel slots so samples are generated concurrently.
#
#   MODEL_NAME=qwen2.5-coder-1.5b ./scripts/serve_model.sh
#   MODEL_NAME=llama-3.2-3b       ./scripts/serve_model.sh
#   MODEL_NAME=qwen2.5-coder-7b   ./scripts/serve_model.sh
#
# The GGUF files are downloaded once into ~/models/<name>/, pinned to a Hugging Face commit and
# checked against their SHA-256. Stop the server with: docker stop minibench-llm
set -euo pipefail

MODEL_NAME="${MODEL_NAME:-qwen2.5-coder-1.5b}"
case "$MODEL_NAME" in
  qwen2.5-coder-1.5b)
    FILE=qwen2.5-coder-1.5b-instruct-q4_k_m.gguf
    URL="https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/resolve/f86cb2c1fa58255f8052cc32aeede1b7482d4361/$FILE"
    SHA256=cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046 ;;
  llama-3.2-3b)
    FILE=Llama-3.2-3B-Instruct-Q4_K_M.gguf
    URL="https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/5ab33fa94d1d04e903623ae72c95d1696f09f9e8/$FILE"
    SHA256=6c1a2b41161032677be168d354123594c0e6e67d2b9227c84f296ad037c728ff ;;
  qwen2.5-coder-7b)
    FILE=qwen2.5-coder-7b-instruct-q4_k_m.gguf
    URL="https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/13fb94bfda8c8cf22497dc57b78f391a9acb426a/$FILE"
    SHA256=509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c ;;
  *) echo "unknown MODEL_NAME=$MODEL_NAME" >&2; exit 2 ;;
esac

MODEL_DIR="${MODEL_DIR:-$HOME/models/$MODEL_NAME}"
IMAGE="ghcr.io/ggml-org/llama.cpp@sha256:1eef6a3a759a0c400eb31cd67ce1a2b881be9fb5f0e1d35368909d2f14fd3316"
THREADS="${THREADS:-3}"
CPUS="${CPUS:-3}"
PARALLEL="${PARALLEL:-4}"
CTX_PER_SLOT="${CTX_PER_SLOT:-4096}"
CONTAINER="${CONTAINER:-minibench-llm}"

mkdir -p "$MODEL_DIR"
if [ ! -f "$MODEL_DIR/$FILE" ]; then
  curl -fL --retry 5 -o "$MODEL_DIR/$FILE.part" "$URL"
  mv "$MODEL_DIR/$FILE.part" "$MODEL_DIR/$FILE"
fi
echo "$SHA256  $MODEL_DIR/$FILE" | shasum -a 256 -c -

# Port 8080 inside the container is where the image's own health check looks.
docker run -d --rm --name "$CONTAINER" --cpus "$CPUS" -p 127.0.0.1:8082:8080 -v "$MODEL_DIR":/models:ro "$IMAGE" \
  -m "/models/$FILE" --host 0.0.0.0 --port 8080 --jinja -c $((CTX_PER_SLOT * PARALLEL)) -np "$PARALLEL" -t "$THREADS" \
  --alias "$MODEL_NAME"
echo "llama-server ($MODEL_NAME) starting on http://127.0.0.1:8082 (stop with: docker stop $CONTAINER)"
