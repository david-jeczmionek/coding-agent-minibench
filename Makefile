# One-command reproduction. `make all` runs the tests, validates the tasks, serves each model in
# turn (greedy run with repair rounds, server-side audit, temperature-0.8 samples scored
# single-shot), then rebuilds the audit, tables and figures. SAMPLES is the number of samples per
# task; SAMPLES_7B overrides it for the 7B model, the slowest one (see the README for the values
# behind the committed results).
PY ?= .venv/bin/python
SAMPLES ?= 5
SAMPLES_7B ?= 3
MODELS ?= qwen2.5-coder-1.5b llama-3.2-3b qwen2.5-coder-7b
export LLM_URL ?= http://127.0.0.1:8082

.PHONY: all venv test validate run audit analyze

venv:
	python3.11 -m venv .venv && $(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest -q -m "not slow"

validate:
	$(PY) -m minibench.validate

run: validate
	for m in $(MODELS); do \
	  n=$(SAMPLES); [ $$m = qwen2.5-coder-7b ] && n=$(SAMPLES_7B); \
	  MODEL_NAME=$$m ./scripts/serve_model.sh && \
	  $(PY) -m minibench.throughput --tag $$m && \
	  $(PY) -m minibench.run --tag $$m --samples 0 && \
	  $(PY) -m minibench.audit --serving $$m && \
	  $(PY) -m minibench.run --tag $$m --no-greedy --samples $$n --sample-repair-rounds 0 --order task; \
	  docker stop minibench-llm; \
	done

audit:
	$(PY) -m minibench.audit

analyze:
	$(PY) -m minibench.analyze

all: test run audit analyze
