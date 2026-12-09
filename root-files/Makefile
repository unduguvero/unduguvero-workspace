# Undugu Vero workspace commands. Repositories remain independent.
SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.ONESHELL:
.NOTPARALLEL:
.DEFAULT_GOAL := help

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
API_DIR := $(ROOT)/uvse-api
WEB_DIR := $(ROOT)/uvse-web
MOBILE_DIR := $(ROOT)/uvse-mobile
NATIVEKIT_DIR := $(ROOT)/uvse-nativekit
SURFACEKIT_DIR := $(ROOT)/uvse-surfacekit
TOKENS_DIR := $(ROOT)/uvse-design-tokens
SITE_DIR := $(ROOT)/uvse-site
HUB_DIR := $(ROOT)/uvse
SOURCE_REPOS := uvse-api uvse-design-tokens uvse-mobile uvse-nativekit uvse-surfacekit uvse-web uvse-site
ALL_REPOS := $(SOURCE_REPOS) uvse
AUTH_REPOS := $(ALL_REPOS) unduguvero-workspace
GRAPH_REPOS := $(AUTH_REPOS)
REPO ?= uvse-api
WORKSPACE_NODE := 24.22.3
WORKSPACE_PNPM := fnm exec --using=$(WORKSPACE_NODE) -- corepack pnpm
MANAGEMENT_DIR := $(abspath $(ROOT)/../unduguvero-workspace)
ANDROID := UVSE_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/root-files/scripts/android-device.sh"
CI_BUDGET_DIR ?= $(abspath $(HOME)/Projects/naneware-infrastructure)
API_DISPOSABLE_DB := uvse_foundation_test

.PHONY: help doctor workspace-doctor auth-check workspace-config-check workspace-stale-check workspace-restore-check workspace-restore-apply workspace-audit-offline workspace-audit-fetch workspace-isolation-check workspace-sync-check status workspace-status workspace-fetch api api-check api-test verify-api verify-api-pg check-fast test-unit test-affected test-failed test-postgres test-migrations test-full benchmark-tests verify-release ci-budget web web-check verify-web site-dev site-check site-lint site-typecheck site-build client admin mobile-check verify-mobile verify-mobile-admin verify-mobile-client verify-mobile-shared verify-mobile-affected verify-mobile-full nativekit nativekit-build nativekit-check verify-nativekit verify-surfacekit verify-tokens verify-all-safe android-doctor android-devices android-reverse android-prebuild-client android-prebuild-admin android-client android-admin android-apk-client android-apk-admin metro-client metro-admin screenshot git-status graph-register graph-check graph-update graph-impact docs-check readiness-report

help:
	@printf '%s\n' \
	  'Undugu Vero workspace — eight product repositories; no command merges or deploys' \
	  '' \
	  'WORKSPACE' \
	  '  make workspace-status          Local branch, SHA, tracking and toolchain pins; no fetch' \
	  '  make workspace-doctor          Check eight product checkouts, the management sibling and toolchain pins' \
	  '  make auth-check                Verify gh-unduguvero account and all nine repositories' \
	  '  make workspace-config-check    Compare parent files with unduguvero-workspace root-files' \
	  '  make workspace-stale-check     Scan active config and private scripts; print paths only' \
	  '  make workspace-restore-check  Check missing/conflicting approved root files' \
	  '  make workspace-restore-apply  Restore only missing approved root files' \
	  '  make workspace-audit-offline Local-only nine-repository audit' \
	  '  make workspace-isolation-check Report GitHub and local resource conflicts' \
	  '  make workspace-fetch CONFIRM_FETCH=yes  Fetch refs only; no pull, merge or reset' \
	  '  make graph-check               Show registered active repositories and graph freshness' \
	  '  make graph-register            Register current checkouts; retain unrelated graph entries' \
	  '  make graph-update REPO=all     Update one graph or all active repos sequentially' \
	  '  make graph-impact REPO=uvse-api Read-only changed-file risk summary from the graph' \
	  '  make docs-check                Check local links in UVSE Markdown docs' \
	  '  make readiness-report          Print evidence-backed mobile launch gate status' \
	  '' \
	  'CHECKS' \
	  '  make check-fast                API lint/types/architecture and non-database unit checks' \
	  '  make test-unit                 API unit and deterministic policy tests' \
	  '  make test-affected BASE=...    Conservative API selection; unknown paths run full regression' \
	  '  make test-failed               Reproduce pytest last-failed tests locally' \
	  '  make test-postgres              Requires UVSE_TEST_DATABASE_URL and exact DB confirmation' \
	  '  make test-migrations            Targeted migration tests on the confirmed disposable DB' \
	  '  make test-full                  Full API regression on confirmed disposable PostgreSQL' \
	  '  make benchmark-tests            Bounded PostgreSQL compatibility worker benchmark' \
	  '  make verify-release             Full PG16+PG17 candidate suite; requires exact confirmations' \
	  '  make ci-budget                  Read the separate Undugu Vero account budget snapshot' \
	  '  make verify-mobile-admin/client/shared/affected/full  Scoped mobile quality tasks' \
	  '  make verify-api                API lint, types, architecture and suite without PG URL' \
	  '  make verify-api-pg UVSE_TEST_DATABASE_URL=... CONFIRM_DISPOSABLE_DB=uvse_foundation_test' \
	  '  make verify-mobile              Contracts, lint, types, tests and Expo web exports' \
	  '  make verify-nativekit           NativeKit package verification; no artifact publication' \
	  '  make verify-surfacekit          Optional web-library checks; not a mobile launch gate' \
	  '  make verify-tokens              Optional design-token package checks' \
	  '  make verify-web                 Optional web checks; no Sanity writes or deployment' \
	  '  make site-dev                   Start the title-only site locally' \
	  '  make site-check                 Run site lint, typecheck and production build' \
	  '  make verify-all-safe             Sequential, non-provider baseline checks' \
	  '' \
	  'ANDROID DEVICE' \
	  '  make android-doctor              Check SDK, JDK and ADB devices' \
	  '  make android-devices             Show ADB transports and selected handset' \
	  '  make android-reverse             Reverse Metro and local API ports over ADB' \
	  '  make android-client/admin         Build and install the selected UVSE app' \
	  '  make android-apk-client/admin     Build debug APK without requiring ADB' \
	  '  make metro-client/admin           Start the selected Metro server' \
	  '  make screenshot                   Save a private handset screenshot under XDG state'

doctor:
	@command -v uv >/dev/null || { echo 'Missing uv'; exit 1; }
	@command -v corepack >/dev/null || { echo 'Missing corepack'; exit 1; }
	@command -v adb >/dev/null || { echo 'Missing adb'; exit 1; }
	@printf 'Workspace: %s\n' '$(ROOT)'
	@printf 'default_node='; node --version || true
	@printf 'workspace_node='; fnm exec --using=$(WORKSPACE_NODE) -- node --version
	@printf 'workspace_pnpm='; fnm exec --using=$(WORKSPACE_NODE) -- corepack pnpm --version
	@printf 'corepack='; fnm exec --using=$(WORKSPACE_NODE) -- corepack --version
	@uv --version
	@$(ANDROID) doctor

workspace-doctor:
	@set -e
	@test -d '$(ROOT)' || { echo 'Workspace root is missing'; exit 2; }
	@command -v fnm >/dev/null || { echo 'Missing fnm; Node pins are not selected'; exit 2; }
	@test "$$(fnm exec --using=$(WORKSPACE_NODE) -- node --version)" = "v$(WORKSPACE_NODE)" || { echo 'Pinned workspace Node is unavailable'; exit 2; }
	@test "$$(fnm exec --using=$(WORKSPACE_NODE) -- corepack pnpm --version)" = '12.21.0' || { echo 'Pinned pnpm 12.21.0 is unavailable'; exit 2; }
	@test -L '$(ROOT)/_local' || { echo 'Workspace _local must remain a symbolic link'; exit 2; }
	@test -d '$(ROOT)/_local' || { echo 'Workspace _local target is unavailable'; exit 2; }
	@set -e
	for repo in $(ALL_REPOS); do
	  path="$(ROOT)/$$repo"
	  [[ -d "$$path/.git" || -f "$$path/.git" ]] || { echo "Missing repository checkout: $$repo"; exit 2; }
	  if [[ -f "$$path/package.json" ]]; then
	    node_pin="$$(cat "$$path/.nvmrc" 2>/dev/null || echo '$(WORKSPACE_NODE)')"
	    package_manager="$$(cd "$$path" && fnm exec --using="$$node_pin" -- node -p "require('./package.json').packageManager || 'unspecified'")"
	    node_engine="$$(cd "$$path" && fnm exec --using="$$node_pin" -- node -p "require('./package.json').engines?.node || 'unspecified'")"
	    pnpm_version="$$(cd "$$path" && fnm exec --using="$$node_pin" -- corepack pnpm --version)"
	    printf '[OK] %s Node=%s engine=%s pnpm=%s manager=%s\n' "$$repo" "$$node_pin" "$$node_engine" "$$pnpm_version" "$$package_manager"
	    [[ "$$node_pin" == '$(WORKSPACE_NODE)' && "$$pnpm_version" == '12.21.0' ]] || { echo "Toolchain pin mismatch: $$repo"; exit 2; }
	  else
	    printf '[OK] %s Python repository\n' "$$repo"
	  fi
	done
	[[ -d '$(MANAGEMENT_DIR)/.git' || -f '$(MANAGEMENT_DIR)/.git' ]] || { echo 'Missing sibling unduguvero-workspace checkout'; exit 2; }
	printf '[OK] unduguvero-workspace management sibling: %s\n' '$(MANAGEMENT_DIR)'
	@printf '[OK] shared local storage: %s\n' "$$(readlink -f '$(ROOT)/_local')"

auth-check:
	@command -v gh-unduguvero >/dev/null || { echo 'Missing gh-unduguvero; use the dedicated account wrapper'; exit 2; }
	@set -e
	account="$$(gh-unduguvero api user --jq .login)"
	[[ "$$account" == 'unduguvero' ]] || { echo 'Refusing non-Undugu Vero GitHub identity'; exit 2; }
	printf 'GitHub account: %s\n' "$$account"
	for repo in $(AUTH_REPOS); do
	  name="$$(gh-unduguvero repo view "unduguvero/$$repo" --json nameWithOwner --jq .nameWithOwner)"
	  [[ "$$name" == "unduguvero/$$repo" ]] || { echo "Repository access mismatch: $$repo"; exit 2; }
	  printf '[OK] %s\n' "$$name"
	done

workspace-config-check:
	python3 '$(MANAGEMENT_DIR)/scripts/workspace_config_audit.py' check-sync --workspace-root '$(ROOT)' --template-dir '$(MANAGEMENT_DIR)/root-files' --manifest '$(MANAGEMENT_DIR)/config/root-files-manifest.json'

workspace-stale-check:
	python3 '$(MANAGEMENT_DIR)/scripts/workspace_config_audit.py' stale-refs --workspace-root '$(ROOT)'

workspace-restore-check:
	UNDUGUVERO_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/scripts/restore-root-config.sh" --check

workspace-restore-apply:
	UNDUGUVERO_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/scripts/restore-root-config.sh" --apply

workspace-audit-offline:
	UNDUGUVERO_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/scripts/unduguvero-repo-audit.sh" --offline

workspace-audit-fetch:
	UNDUGUVERO_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/scripts/unduguvero-repo-audit.sh" --fetch

workspace-isolation-check:
	UNDUGUVERO_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/scripts/workspace-isolation-check.sh"

workspace-sync-check:
	UNDUGUVERO_WORKSPACE_ROOT="$(ROOT)" bash "$(MANAGEMENT_DIR)/scripts/sync-main.sh" --check

workspace-status:
	@set -e
	for repo in $(AUTH_REPOS); do
	  if [[ "$$repo" == unduguvero-workspace ]]; then path="$(MANAGEMENT_DIR)"; else path="$(ROOT)/$$repo"; fi
	  printf '\n== %s ==\n' "$$repo"
	  if [[ ! -e "$$path/.git" ]]; then printf '[MISSING] %s\n' "$$path"; continue; fi
	  git -C "$$path" status --short --branch
	  printf 'branch='; git -C "$$path" branch --show-current || true
	  printf 'head='; git -C "$$path" rev-parse HEAD
	  upstream="$$(git -C "$$path" rev-parse --abbrev-ref --symbolic-full-name '@{u}' 2>/dev/null || true)"
	  if [[ -n "$$upstream" ]]; then
	    printf 'tracking=%s\n' "$$upstream"
	    printf 'head_vs_tracking (ahead behind)='
	    git -C "$$path" rev-list --left-right --count "HEAD...$$upstream"
	  else
	    printf 'tracking=none\n'
	  fi
	  if git -C "$$path" show-ref --verify --quiet refs/remotes/origin/main; then
	    printf 'origin/main='; git -C "$$path" rev-parse refs/remotes/origin/main
	    printf 'head_vs_origin_main (ahead behind)='; git -C "$$path" rev-list --left-right --count HEAD...refs/remotes/origin/main
	  else
	    printf 'origin/main=unavailable (run make workspace-fetch CONFIRM_FETCH=yes)\n'
	  fi
	  printf 'untracked_files='; git -C "$$path" status --porcelain | awk 'BEGIN {n=0} /^\?\?/ {n++} END {print n}'
	  if [[ -f "$$path/package.json" ]]; then
	    node_pin="$$(cat "$$path/.nvmrc" 2>/dev/null || echo '$(WORKSPACE_NODE)')"
	    node_engine="$$(cd "$$path" && fnm exec --using="$$node_pin" -- node -p "require('./package.json').engines?.node || 'unspecified'")"
	    package_pin="$$(cd "$$path" && fnm exec --using="$$node_pin" -- node -p "require('./package.json').packageManager || 'unspecified'")"
	    pnpm_version="$$(cd "$$path" && fnm exec --using="$$node_pin" -- corepack pnpm --version)"
	    printf 'node_pin=%s node_engine=%s package_manager_pin=%s resolved_node=%s resolved_pnpm=%s\n' "$$node_pin" "$$node_engine" "$$package_pin" "$$(cd "$$path" && fnm exec --using="$$node_pin" -- node --version)" "$$pnpm_version"
	  fi
	  if [[ -f "$$path/.python-version" ]]; then
	    printf 'python_pin=%s installed_uv=%s\n' "$$(cat "$$path/.python-version")" "$$(uv --version)"
	  fi
	done
	printf '\nAndroid toolchain (installed versions only)\n'
	java -version 2>&1 | head -n 1 || true
	if [[ -x "$(ROOT)/uvse-mobile/apps/client/android/gradlew" ]]; then
	  printf 'Gradle wrapper: present in Client Android project\n'
	  gradle_props="$(ROOT)/uvse-mobile/apps/client/android/gradle/wrapper/gradle-wrapper.properties"
	  printf 'gradle_wrapper_pin=%s\n' "$$(sed -n 's|.*gradle-\([0-9.]*\)-.*|\1|p' "$$gradle_props" | head -n 1)"
	elif [[ -x "$(ROOT)/uvse-mobile/android/gradlew" ]]; then
	  printf 'Gradle wrapper: present in Mobile Android project\n'
	else
	  printf 'Gradle wrapper: generated by the guarded Expo prebuild flow\n'
	fi
	if command -v gradle >/dev/null; then printf 'installed_gradle=%s\n' "$$(gradle --version | sed -n 's/^Gradle //p' | head -n 1)"; else printf 'installed_gradle=wrapper only (global command absent)\n'; fi
	adb version | head -n 2 || true
	printf 'ANDROID_HOME=%s\n' "$${ANDROID_HOME:-unset}"
	printf 'ANDROID_SDK_ROOT=%s\n' "$${ANDROID_SDK_ROOT:-unset}"

workspace-fetch:
	@test "$${CONFIRM_FETCH:-}" = yes || { echo 'Set CONFIRM_FETCH=yes to fetch origin refs. No branch will be changed.'; exit 2; }
	@set -e
	for repo in $(AUTH_REPOS); do
	  if [[ "$$repo" == unduguvero-workspace ]]; then path="$(MANAGEMENT_DIR)"; else path="$(ROOT)/$$repo"; fi
	  [[ -e "$$path/.git" ]] || { printf '[SKIP] missing %s\n' "$$repo"; continue; }
	  printf '\n== fetch %s ==\n' "$$repo"
	  git -C "$$path" fetch origin
	done
	@echo 'Fetched refs only; no pull, merge, reset, branch deletion or prune performed.'

status: workspace-status
	@printf '\nListening local ports\n'
	@for port in 8100 8101 8102 8103 8181 8182 8084 3000 3001 3002 3003 3100 3101 3102 5173; do \
	  if command -v ss >/dev/null && ss -ltn "sport = :$$port" | tail -n +2 | grep -q .; then printf '[LISTENING] %s\n' "$$port"; else printf '[FREE] %s\n' "$$port"; fi; \
	done

api:
	@test -f '$(API_DIR)/pyproject.toml'
	cd '$(API_DIR)'
	exec uv run uvicorn uvse_api.main:app --reload --host "$${UVSE_API_HOST:-127.0.0.1}" --port "$${UVSE_API_PORT:-8100}"

api-check:
	cd '$(API_DIR)'
	uv lock --check
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src/
	uv run pyright
	uv run python scripts/check_architecture.py
	git diff --check

verify-api:
	cd '$(API_DIR)'
	uv lock --check
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src/
	uv run pyright
	uv run python scripts/check_architecture.py
	env -u UVSE_TEST_DATABASE_URL uv run pytest -q
	git diff --check
	@echo 'API suite ran without UVSE_TEST_DATABASE_URL; any PostgreSQL skips remain unverified.'

verify-api-pg:
	@test -n "$${UVSE_TEST_DATABASE_URL:-}" || { echo 'Set UVSE_TEST_DATABASE_URL to the guarded disposable PostgreSQL target.'; exit 2; }
	@test "$${CONFIRM_DISPOSABLE_DB:-}" = uvse_foundation_test || { echo 'Set CONFIRM_DISPOSABLE_DB=uvse_foundation_test to run destructive integration fixtures.'; exit 2; }
	@python3 -c 'import os, urllib.parse; u=urllib.parse.urlsplit(os.environ["UVSE_TEST_DATABASE_URL"]); assert u.scheme in {"postgresql", "postgresql+psycopg"}, "Expected PostgreSQL"; assert u.hostname in {"127.0.0.1", "localhost", "::1"}, "Refusing non-loopback database"; assert u.port == 32768, "Refusing unexpected PostgreSQL port"; assert u.path == "/uvse_foundation_test", "Refusing unexpected database name"; print("Guard accepted loopback disposable uvse_foundation_test on port 32768; credentials redacted")'
	cd '$(API_DIR)'
	uv lock --check
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src/
	uv run pyright
	uv run python scripts/check_architecture.py
	uv run pytest -q
	git diff --check

api-test: verify-api-pg

# API P0 verification commands delegate to the owning repository's tested
# selector. Database and release targets require the exact disposable-root
# acknowledgement in addition to the API's strict URL/version checks.
check-fast:
	@echo '[scope] API fast static and deterministic unit/policy checks; PostgreSQL tests deferred.'
	$(MAKE) -C '$(API_DIR)' check-fast

test-unit:
	@echo '[scope] API unit/policy tests only; database and migration tests deferred.'
	$(MAKE) -C '$(API_DIR)' test-unit

test-affected:
	@echo '[scope] API conservative affected selection; unknown or shared changes fail closed to full regression.'
	$(MAKE) -C '$(API_DIR)' test-affected $(if $(BASE),BASE='$(BASE)',) $(if $(HEAD),HEAD='$(HEAD)',)

test-failed:
	@echo '[scope] API pytest last-failed reproduction; no database URL is added implicitly.'
	$(MAKE) -C '$(API_DIR)' test-failed

test-postgres:
	@test "$${CONFIRM_DISPOSABLE_DB:-}" = '$(API_DISPOSABLE_DB)' || { echo 'Set CONFIRM_DISPOSABLE_DB=$(API_DISPOSABLE_DB) after checking UVSE_TEST_DATABASE_URL.'; exit 2; }
	@test -n "$${UVSE_TEST_DATABASE_URL:-}" || { echo 'Set UVSE_TEST_DATABASE_URL to the guarded loopback disposable test database.'; exit 2; }
	@echo '[scope] Running API PostgreSQL integration tests against the confirmed disposable database.'
	$(MAKE) -C '$(API_DIR)' test-postgres

test-migrations:
	@test "$${CONFIRM_DISPOSABLE_DB:-}" = '$(API_DISPOSABLE_DB)' || { echo 'Set CONFIRM_DISPOSABLE_DB=$(API_DISPOSABLE_DB) after checking UVSE_TEST_DATABASE_URL.'; exit 2; }
	@test -n "$${UVSE_TEST_DATABASE_URL:-}" || { echo 'Set UVSE_TEST_DATABASE_URL to the guarded loopback disposable test database.'; exit 2; }
	@echo '[scope] Running targeted API migration tests against the confirmed disposable database.'
	$(MAKE) -C '$(API_DIR)' test-migrations

test-full:
	@test "$${CONFIRM_DISPOSABLE_DB:-}" = '$(API_DISPOSABLE_DB)' || { echo 'Set CONFIRM_DISPOSABLE_DB=$(API_DISPOSABLE_DB) after checking UVSE_TEST_DATABASE_URL.'; exit 2; }
	@test -n "$${UVSE_TEST_DATABASE_URL:-}" || { echo 'Set UVSE_TEST_DATABASE_URL to the guarded loopback disposable test database.'; exit 2; }
	@echo '[scope] Running full API regression on the confirmed disposable database.'
	$(MAKE) -C '$(API_DIR)' test-full

benchmark-tests:
	@test "$${CONFIRM_DISPOSABLE_DB:-}" = '$(API_DISPOSABLE_DB)' || { echo 'Set CONFIRM_DISPOSABLE_DB=$(API_DISPOSABLE_DB) after checking UVSE_TEST_DATABASE_URL.'; exit 2; }
	@test -n "$${UVSE_TEST_DATABASE_URL:-}" || { echo 'Set UVSE_TEST_DATABASE_URL to the guarded loopback disposable test database.'; exit 2; }
	@echo '[scope] Running bounded API PostgreSQL worker benchmarks on the confirmed disposable database.'
	$(MAKE) -C '$(API_DIR)' benchmark-tests

verify-release:
	@test "$${CONFIRM_DISPOSABLE_DB:-}" = '$(API_DISPOSABLE_DB)' || { echo 'Set CONFIRM_DISPOSABLE_DB=$(API_DISPOSABLE_DB) after checking both PostgreSQL URLs.'; exit 2; }
	@test -n "$${UVSE_TEST_DATABASE_URL_PG16:-}" && test -n "$${UVSE_TEST_DATABASE_URL_PG17:-}" || { echo 'Set both disposable UVSE_TEST_DATABASE_URL_PG16 and UVSE_TEST_DATABASE_URL_PG17.'; exit 2; }
	@echo '[scope] Full exact-candidate regression on separate PostgreSQL 16 and 17 disposable targets; this does not replace HOSTAFRICA/release approval gates.'
	$(MAKE) -C '$(API_DIR)' verify-release

ci-budget:
	@test -d '$(CI_BUDGET_DIR)' || { echo 'CI budget manager checkout missing; set CI_BUDGET_DIR to naneware-infrastructure.'; exit 2; }
	cd '$(CI_BUDGET_DIR)'
	exec uv run --frozen infra ci budget --owner unduguvero

web:
	cd '$(WEB_DIR)'
	exec $(WORKSPACE_PNPM) dev

verify-web:
	cd '$(WEB_DIR)'
	$(WORKSPACE_PNPM) lint
	$(WORKSPACE_PNPM) typecheck
	$(WORKSPACE_PNPM) build

web-check: verify-web

site-dev:
	cd '$(SITE_DIR)' && exec $(WORKSPACE_PNPM) dev

site-lint:
	cd '$(SITE_DIR)' && $(WORKSPACE_PNPM) lint

site-typecheck:
	cd '$(SITE_DIR)' && $(WORKSPACE_PNPM) typecheck

site-build:
	cd '$(SITE_DIR)' && $(WORKSPACE_PNPM) build

site-check: site-lint site-typecheck site-build

client:
	$(ANDROID) metro-client

admin:
	$(ANDROID) metro-admin

verify-mobile:
	cd '$(MOBILE_DIR)'
	$(WORKSPACE_PNPM) contracts:check
	$(WORKSPACE_PNPM) lint
	$(WORKSPACE_PNPM) typecheck
	$(WORKSPACE_PNPM) test
	$(WORKSPACE_PNPM) build
	git diff --check

mobile-check: verify-mobile

verify-mobile-admin:
	cd '$(MOBILE_DIR)'
	$(WORKSPACE_PNPM) run ci:admin

verify-mobile-client:
	cd '$(MOBILE_DIR)'
	$(WORKSPACE_PNPM) run ci:client

verify-mobile-shared:
	cd '$(MOBILE_DIR)'
	$(WORKSPACE_PNPM) run ci:shared

verify-mobile-affected:
	cd '$(MOBILE_DIR)'
	$(WORKSPACE_PNPM) run ci:affected

verify-mobile-full:
	cd '$(MOBILE_DIR)'
	$(WORKSPACE_PNPM) run ci:full

verify-nativekit:
	cd '$(NATIVEKIT_DIR)'
	$(WORKSPACE_PNPM) verify

nativekit-check: verify-nativekit

nativekit-build:
	cd '$(NATIVEKIT_DIR)'
	$(WORKSPACE_PNPM) --filter @uvse/nativekit build

verify-surfacekit:
	cd '$(SURFACEKIT_DIR)'
	$(WORKSPACE_PNPM) verify:ci
	$(WORKSPACE_PNPM) check:attributions
	$(WORKSPACE_PNPM) check:production-licenses
	$(WORKSPACE_PNPM) test:astro

verify-tokens:
	cd '$(TOKENS_DIR)'
	$(WORKSPACE_PNPM) check

verify-all-safe: verify-api verify-mobile verify-nativekit docs-check graph-check workspace-config-check workspace-stale-check
	@echo 'Safe source checks completed. This does not prove Postgres mutation, release APK, device accessibility, provider, legal approval, restore or production readiness.'

android-doctor:
	$(ANDROID) doctor

android-devices:
	$(ANDROID) devices

android-reverse:
	$(ANDROID) reverse

android-client:
	$(ANDROID) client

android-admin:
	$(ANDROID) admin

android-apk-client:
	$(ANDROID) apk-client

android-apk-admin:
	$(ANDROID) apk-admin

android-prebuild-client:
	$(ANDROID) prebuild client

android-prebuild-admin:
	$(ANDROID) prebuild admin

metro-client:
	$(ANDROID) metro-client

metro-admin:
	$(ANDROID) metro-admin

screenshot:
	$(ANDROID) screenshot

git-status: workspace-status

graph-register:
	@command -v code-review-graph >/dev/null || { echo 'Missing code-review-graph'; exit 2; }
	@set -e
	for repo in $(GRAPH_REPOS); do
	  path="$(ROOT)/$$repo"
	  if [[ "$$repo" == unduguvero-workspace ]]; then path="$(MANAGEMENT_DIR)"; fi
	  [[ -d "$$path/.git" || -f "$$path/.git" ]] || { printf '[SKIP] no checkout: %s\n' "$$repo"; continue; }
	  if code-review-graph repos | grep -Fq "$$path"; then printf '[OK] registered replacement %s\n' "$$repo"; else code-review-graph register "$$path" --alias "$$repo"; fi
	done
	for repo in $(GRAPH_REPOS); do
	  path="$(ROOT)/$$repo"
	  if [[ "$$repo" == unduguvero-workspace ]]; then path="$(MANAGEMENT_DIR)"; fi
	  code-review-graph repos | grep -Fq "$$path" || { echo "Replacement registration missing: $$repo"; exit 2; }
	done
	legacy_root="$${UNDUGUVERO_LEGACY_WORKSPACE_ROOT:-$(abspath $(ROOT)/../undugu-vero)}"
	for repo in $(ALL_REPOS); do
	  old_path="$$legacy_root/$$repo"
	  if code-review-graph repos | grep -Fq "$$old_path"; then code-review-graph unregister "$$old_path"; printf '[REMOVED] obsolete UVSE path %s\n' "$$old_path"; fi
	done
	@echo 'Current registrations were verified before old workspace paths were removed; unrelated entries were left unchanged.'

graph-check:
	@command -v code-review-graph >/dev/null || { echo 'code-review-graph is not installed'; exit 2; }
	@code-review-graph --version
	@code-review-graph repos
	@set -e
	for repo in $(GRAPH_REPOS); do
	  path="$(ROOT)/$$repo"
	  if [[ "$$repo" == unduguvero-workspace ]]; then path="$(MANAGEMENT_DIR)"; fi
	  printf '\n== graph %s ==\n' "$$repo"
	  if [[ -f "$$path/.code-review-graph/graph.db" ]]; then code-review-graph status --repo "$$path"; else printf '[MISSING] run make graph-update REPO=%s\n' "$$repo"; fi
	done

graph-update:
	@command -v code-review-graph >/dev/null || { echo 'code-review-graph is not installed'; exit 2; }
	@set -e
	if [[ "$(REPO)" == all ]]; then repos="$(GRAPH_REPOS)"; else repos="$(REPO)"; fi
	for repo in $$repos; do
	  case " $(GRAPH_REPOS) " in *" $$repo "*) ;; *) echo "Unknown active repository: $$repo"; exit 2;; esac
	  path="$(ROOT)/$$repo"
	  if [[ "$$repo" == unduguvero-workspace ]]; then path="$(MANAGEMENT_DIR)"; fi
	  [[ -d "$$path/.git" || -f "$$path/.git" ]] || { echo "Missing checkout: $$path"; exit 2; }
	  printf '\n== update graph %s ==\n' "$$repo"
	  if [[ -f "$$path/.code-review-graph/graph.db" ]]; then code-review-graph update --repo "$$path"; else code-review-graph build --repo "$$path"; fi
	done

graph-impact:
	@command -v code-review-graph >/dev/null || { echo 'code-review-graph is not installed'; exit 2; }
	@case " $(GRAPH_REPOS) " in *" $(REPO) "*) ;; *) echo "Unknown active repository: $(REPO)"; exit 2;; esac
	@repo_path="$(ROOT)/$(REPO)"; [[ "$(REPO)" != unduguvero-workspace ]] || repo_path="$(MANAGEMENT_DIR)"; code-review-graph detect-changes --repo "$$repo_path" --brief

docs-check:
	@test -f '$(HUB_DIR)/tooling/workspace/check_docs.py' || { echo 'Missing uvse workspace documentation checker'; exit 2; }
	PYTHONDONTWRITEBYTECODE=1 python3 '$(HUB_DIR)/tooling/workspace/check_docs.py'
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s '$(HUB_DIR)/tooling/workspace' -p 'test_*.py' -v

readiness-report:
	@test -f '$(HUB_DIR)/tooling/workspace/readiness_report.py' || { echo 'Missing UVSE readiness report renderer'; exit 2; }
	python3 '$(HUB_DIR)/tooling/workspace/readiness_report.py'
