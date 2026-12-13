# One-command reproduction. `make all` validates the tasks, serves each model in turn, runs the
# benchmark and rebuilds the tables and figures. SAMPLES is the number of temperature-0.8
# samples per task (the committed results used 5; see the README).
PY ?= .venv/bin/python
SAMPLES ?= 5
MODELS ?= qwen2.5-coder-1.5b llama-3.2-3b qwen2.5-coder-7b
export LLM_URL ?= http://127.0.0.1:8082

.PHONY: all venv test validate run analyze

venv:
	python3.11 -m venv .venv && $(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest -q

validate:
	$(PY) -m minibench.validate

run: validate
	for m in $(MODELS); do \
	  MODEL_NAME=$$m ./scripts/serve_model.sh && \
	  $(PY) -m minibench.throughput --tag $$m && \
	  $(PY) -m minibench.run --tag $$m --samples $(SAMPLES); \
	  docker stop minibench-llm; \
	done

analyze:
	$(PY) -m minibench.analyze

all: test run analyze
