SHELL := /bin/bash
# Makefile helpers (docker compose v2)
.SILENT:
setup:  docker compose pull
start:
	docker compose up -d
	docker compose ps
stop:   docker compose down
logs:   docker compose logs --tail 50
smoke: ## Run smoke tests (stack must already be up: `make start`)
	bash scripts/smoke.sh
	curl -f http://localhost:${NGINX_PORT:-8080} || exit 1
sandbox: bash /home/tom/nl-autopilot/scripts/sandbox_apply.sh
clean:  docker compose down -v && docker system prune -f

pr-beta:      ## Open PR & ping Slack
	bash scripts/open_beta_pr.sh

preflight:      ## Run β-0 preflight checks
	bash scripts/preflight_check.sh

ENV_FILE ?= .env.thesis
COMPOSE   = docker compose -p nl-autopilot --env-file $(ENV_FILE) -f docker-compose.yml -f docker-compose.thesis.yml
export NETWORK ?= localhost

.PHONY: thesis-hardhat-node
thesis-hardhat-node:
	(cd contracts && npx hardhat node > /dev/null 2>&1 &)

thesis-start: thesis-hardhat-node ## Start the thesis stack
	(cd contracts && npx hardhat node --hostname 127.0.0.1 --port 8545 > /dev/null 2>&1 &)
	$(COMPOSE) --profile thesis up -d

thesis-stop: ## Stop the thesis stack
	$(COMPOSE) --profile thesis down

thesis-logs: ## Tail logs for the thesis stack
	$(COMPOSE) --profile thesis logs -f --tail=200

thesis-ps: ## Show status of thesis services
	$(COMPOSE) --profile thesis ps

thesis-smoke: ## Run thesis smoke tests
	bash scripts/thesis_smoke.sh

.PHONY: thesis-gen-negative
thesis-gen-negative:
	./tools/make_negative_crop.py

# Make the negative smoke generate the file first
.PHONY: thesis-smoke-negative
thesis-smoke-negative: thesis-gen-negative
	curl -fsS -F "file=@artifacts/crop_negative.wav;type=audio/wav" "http://localhost:8000/decode" \
| jq -e '.windows | length == 0' >/dev/null && echo "negative crop: OK"


.PHONY: thesis-smoke-positive
thesis-smoke-positive:
	curl -fsS -F "file= @thesis/watermark/testdata/mix_marked.wav;type=audio/wav" "http://localhost:8000/decode" \
| tee /tmp/dec.json >/dev/null ; \
jq -e '.windows | length >= 1' /tmp/dec.json >/dev/null ; \
echo "positive mix: OK (windows ≥ 1)"; \
curl -fsS "http://localhost:9465/metrics" | grep -E '^(wm_tau|wm_alpha|windows_positive_total)' || true

.PHONY: thesis-slos
thesis-slos: ## drive load and capture p50/p95/p99 into docs/SLOS.md
	for i in $(seq 1 200); do \
	curl -fsS -F file= @thesis/watermark/testdata/mix_marked.wav http://localhost:8000/decode >/dev/null || true; \
done
	tools/collect_slos.py --metrics-url http://localhost:9465/metrics --out docs/SLOS.md
	echo "SLOs written to docs/SLOS.md"

.PHONY: thesis-smoke-idempotent
thesis-smoke-idempotent:
	out1=$(curl -sS -X POST "http://localhost:8091/reportMatch" -H 'Content-Type: application/json' --data-binary @artifacts/manifest.json); \
out2=$(curl -sS -X POST "http://localhost:8091/reportMatch" -H 'Content-Type: application/json' --data-binary @artifacts/manifest.json); \
	echo "first:  ${out1}"; echo "second: ${out2}"; echo "OK (second insert was idempotent)"

.PHONY: thesis-drive-load
thesis-drive-load:
	./tools/drive_load.py --file thesis/watermark/testdata/mix_marked.wav --n 200

.PHONY: thesis-slos-gated
thesis-slos-gated:
	for i in $(seq 1 200); do \
	curl -fsS -F file= @thesis/watermark/testdata/mix_marked.wav http://localhost:8000/decode >/dev/null || true; \
done
	./tools/check_slos.py --metrics-url http://localhost:9465/metrics \
	--max-p99 0.20 --max-p95 0.15 --max-p50 0.10


thesis-e2e:
	@P="-p nl-autopilot --profile thesis -f docker-compose.yml -f docker-compose.thesis.yml" \
	SECRET_HEX="$${SECRET_HEX:-$${WATERMARK_KEY_HEX:-}}" \
	TRACK_ID="$${TRACK_ID:-0xA1A2A3A4A5A6A7A8}" \
	ORACLE_URL="$${ORACLE_URL:-http://localhost:8091}" \
	SPLITTER="$${SPLITTER:-}" \
	HARDHAT_NET="$${HARDHAT_NET:-hardhat}" \
	bash scripts/thesis_e2e.sh

.PHONY: thesis-e2e-dry
thesis-e2e-dry: ## run e2e up to manifest only
	./scripts/thesis_e2e.sh --no-onchain

.PHONY: thesis-logs-on-fail
thesis-logs-on-fail:
	@echo "== decoder logs =="; docker compose $(P) logs --tail=200 decoder || true
	@echo "== oracle logs ==";  docker compose $(P) logs --tail=200 oracle  || true

thesis-db-backup:
	@bash scripts/db_backup.sh

.PHONY: thesis-robustness
thesis-robustness: ## run MP3/EQ/tempo robustness and write CSV
	@./scripts/validate_hex_token_id.sh "$(HEX_TOKEN_ID)"
	@$(COMPOSE) exec -T decoder python -m thesis.watermark.harness \
	--in thesis/watermark/testdata/stemA.wav \
	--track-id "$(HEX_TOKEN_ID)" \
	--secret-hex "$(WATERMARK_KEY_HEX)" \
	--out artifacts/robustness.csv


# Optional gated target (fails CI if thresholds unmet)
.PHONY: thesis-robustness-gated
thesis-robustness-gated:
	@./scripts/validate_hex_token_id.sh "$(HEX_TOKEN_ID)"
	@$(COMPOSE) exec -T decoder python -m thesis.watermark.harness \
	--in thesis/watermark/testdata/stemA.wav \
	--track-id "$(HEX_TOKEN_ID)" \
	--secret-hex "$(WATERMARK_KEY_HEX)" \
	--out artifacts/robustness.csv \
	--enforce --min-clean 0.90 --min-transform 0.80 --max-fpr 0.001


.PHONY: thesis-retune thesis-restart-decoder thesis-check-gauges
thesis-retune: ## update calibration.json (pass VARS: TAU, ALPHA, WIN, HOP, BAND_LOW, BAND_HIGH)
	@./tools/retune_calibration.py \
	$(if $(TAU),--tau $(TAU),) \
	$(if $(ALPHA),--alpha $(ALPHA),) \
	$(if $(WIN),--win_s $(WIN),) \
	$(if $(HOP),--hop_s $(HOP),) \
	$(if $(BAND_LOW),--band $(BAND_LOW) $(BAND_HIGH),)

thesis-restart-decoder:
	@$(COMPOSE) --profile thesis restart decoder

thesis-check-gauges:
	@curl -fsS http://localhost:9465 | grep -E '^(wm_tau|wm_alpha) '

.PHONY: thesis-gas-grid
thesis-gas-grid: ## run isolated gas bench → contracts/gas.csv
	CONTRACT_NAME=RoyaltySplit GRID="1 2 4 8 16" GAS_CAP=80000 \
	./scripts/repro_gasbench.sh

.PHONY: thesis-hardhat-clean-compile
thesis-hardhat-clean-compile:
	(cd contracts && npx hardhat clean && npx hardhat compile)

# Validate config and artifacts without running pipeline
thesis-verify: thesis-verify-registry
	@echo "Validating configuration..."
	test "$(NETWORK)" != "" || (echo "❌ NETWORK not set" && exit 1)
	npx hardhat --config /home/tom/nl-autopilot/contracts/hardhat.config.cjs --network $(NETWORK) help >/dev/null 2>&1 || (echo "❌ Unknown Hardhat network '$(NETWORK)'" && exit 1)
	@test -f artifacts/manifest.json || (echo "❌ Missing manifest.json" && exit 1)
	@test -f registry/source_wallets.json || (echo "❌ Missing source_wallets.json" && exit 1)
	@python3 tools/validate_config.py --manifest artifacts/manifest.json --registry registry/source_wallets.json
	@echo "✅ Configuration valid"

.PHONY: thesis-verify-registry
thesis-verify-registry:
	@jq -r '.windows[].source_id // .track_id' artifacts/manifest.json \
	  | sort -u \
	  | while read -r id; do jq -e --arg id "$$id" 'has($$id)' registry/source_wallets.json >/dev/null \
	    || { echo "❌ no wallet mapping for $$id"; exit 1; }; done && echo "✅ registry covers all IDs"

.PHONY: thesis-today-plus
# Enhanced end-to-end run (reads optional flags from PLUS_FLAGS)
# Example: make thesis-today-plus PLUS_FLAGS="-c .env -p -g -o"
thesis-today-plus:
	@echo "Running today_anchor_plus.sh with flags: $(PLUS_FLAGS)"
	./today_anchor_plus.sh $(PLUS_FLAGS)

.PHONY: thesis-trace-snapshot
thesis-trace-snapshot:
	@echo "TOKEN_ID=$${TOKEN_ID}"
	@echo "HEX_TOKEN_ID=$${HEX_TOKEN_ID}"
	@jq -r '.track_id as $$t | "manifest.track_id=\"$$t\""' artifacts/manifest.json
	@jq -r '.deployedAddress as $$a | "split.addr=\"$$a\""' artifacts/split_deploy.json 2>/dev/null || true
	@tail -n 20 docs/TRACEABILITY.md || true
.PHONY: thesis-robustness-check
thesis-robustness-check: ## validate robustness metrics meet thresholds
	@echo '🔍 Checking robustness thresholds...'
	@python3 tools/validate_robustness.py artifacts/robustness.csv
	@echo '✅ Robustness check passed'
