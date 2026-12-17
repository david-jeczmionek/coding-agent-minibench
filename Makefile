# One-command reproduction. `make all` runs the tests, validates the tasks, serves each model in
# turn (greedy run with repair rounds, server-side audit, temperature-0.8 samples scored
# single-shot), then rebuilds the audit, tables and figures. SAMPLES is the number of samples per
# task; SAMPLES_7B overrides it for the 7B model, the slowest one (see the README for the values
# behind the committed results).
PY ?= .venv/bin/python
SAMPLES ?= 5
SAMPLES_7B ?= 3
# The low-temperature runs: LOW_T_SAMPLES samples per task at LOW_T, into results/<model>-t<LOW_T>/.
LOW_T ?= 0.2
LOW_T_SAMPLES ?= 3
HARDWARE ?= $(shell uname -m) CPU, llama.cpp in Docker
MODELS ?= qwen2.5-coder-1.5b llama-3.2-3b qwen2.5-coder-7b
SERVE ?= ./scripts/serve_model.sh
DOCKER ?= docker
export LLM_URL ?= http://127.0.0.1:8082

.PHONY: help all venv lint format test validate run run-models run-low-temperature repair-rerun audit analyze

help:  ## list the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

venv:  ## create .venv with the runtime and lint dependencies
	python3.11 -m venv .venv && $(PY) -m pip install -r requirements-dev.txt

lint:  ## ruff check and ruff format --check
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

format:  ## apply ruff format and the safe ruff fixes
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

test:  ## fast tests, including validation of every task (what CI runs)
	$(PY) -m pytest -q -m "not slow"

validate:  ## check every task: reference passes, stub fails, examples match
	$(PY) -m minibench.validate

run: validate  ## serve each model in turn and generate and score (needs Docker)
	$(MAKE) run-models

# Stops at the first failed step (a failed job included) and stops that model's server first.
run-models:  ## the model part of `run`, without the task validation
	for m in $(MODELS); do \
	  n=$(SAMPLES); [ $$m = qwen2.5-coder-7b ] && n=$(SAMPLES_7B); \
	  MODEL_NAME=$$m $(SERVE) || exit 1; \
	  $(PY) -m minibench.throughput --tag $$m && \
	  $(PY) -m minibench.run --tag $$m --samples 0 && \
	  $(PY) -m minibench.audit --serving $$m && \
	  $(PY) -m minibench.run --tag $$m --no-greedy --samples $$n --sample-repair-rounds 0 --order task; \
	  status=$$?; $(DOCKER) stop minibench-llm; \
	  [ $$status -eq 0 ] || exit $$status; \
	done

# Sampled runs only, scored single-shot like the temperature-0.8 samples; same failure handling.
# The greedy repair rounds again with the current feedback (minibench.repair_rerun), from the
# stored first attempts, then the serving audit (longest conversation against the context).
# 8192-token slots: the v2 feedback quotes the failing tests and the full assert messages, so a
# conversation can outgrow the 4096 tokens per slot of the other runs. REPAIR_SLOTS=1 halves the
# server's memory for the context (a server with two slots was killed for lack of memory once).
REPAIR_THREADS ?= 6
REPAIR_SLOTS ?= 2
repair-rerun:  ## rerun the greedy repair rounds of every model with the current feedback
	for m in $(MODELS); do \
	  MODEL_NAME=$$m THREADS=$(REPAIR_THREADS) CPUS=$(REPAIR_THREADS) PARALLEL=$(REPAIR_SLOTS) \
	    CTX_PER_SLOT=8192 $(SERVE) || exit 1; \
	  $(PY) -m minibench.repair_rerun --tag $$m --workers $(REPAIR_SLOTS) --hardware \
	    "$(HARDWARE), $(REPAIR_THREADS) CPU threads, parallel slots: $(REPAIR_SLOTS), 8192 tokens each" && \
	  $(PY) -m minibench.audit --serving $$m; \
	  status=$$?; $(DOCKER) stop minibench-llm; \
	  [ $$status -eq 0 ] || exit $$status; \
	done

run-low-temperature:  ## samples at LOW_T for every model, in results/<model>-t<LOW_T>/
	for m in $(MODELS); do \
	  MODEL_NAME=$$m $(SERVE) || exit 1; \
	  $(PY) -m minibench.run --tag $$m-t$(LOW_T) --no-greedy --samples $(LOW_T_SAMPLES) \
	    --temperature $(LOW_T) --sample-repair-rounds 0 --order task --hardware "$(HARDWARE)"; \
	  status=$$?; $(DOCKER) stop minibench-llm; \
	  [ $$status -eq 0 ] || exit $$status; \
	done

audit:  ## harness audit written to results/harness_audit.json
	$(PY) -m minibench.audit

analyze:  ## summary.json, summary.md and figures from the stored results
	$(PY) -m minibench.analyze

all: test run audit analyze  ## the whole reproduction
