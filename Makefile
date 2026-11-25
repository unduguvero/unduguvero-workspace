SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c
.DEFAULT_GOAL := help
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
WORKSPACE_ROOT ?= $(abspath $(ROOT)/../unduguvero)

.PHONY: help test restore-check restore-apply workspace-audit-offline workspace-audit-fetch workspace-isolation-check workspace-sync-check bootstrap

help:
	@printf '%s\n' \
	  'Undugu Vero workspace management' \
	  '  make test                         Run standalone Python and restoration tests' \
	  '  make restore-check                Check canonical root configuration (read-only)' \
	  '  make restore-apply                Restore missing allowlisted root files' \
	  '  make workspace-audit-offline      Audit local repository state' \
	  '  make workspace-audit-fetch        Fetch tracking refs and audit' \
	  '  make workspace-isolation-check    Report identity, remotes and isolation conflicts' \
	  '  make workspace-sync-check         Preflight main synchronization' \
	  '  make bootstrap                   Report missing checkouts and private configuration'

test:
	bash -n scripts/*.sh root-files/scripts/*.sh
	python3 -m unittest discover -s tests -v
	python3 -m compileall -q scripts tests
	scripts/test-restore-root-config.sh

restore-check:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/restore-root-config.sh --check

restore-apply:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/restore-root-config.sh --apply

workspace-audit-offline:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/unduguvero-repo-audit.sh --offline --format text

workspace-audit-fetch:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/unduguvero-repo-audit.sh --fetch --format text

workspace-isolation-check:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/workspace-isolation-check.sh

workspace-sync-check:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/sync-main.sh --check

bootstrap:
	UNDUGUVERO_WORKSPACE_ROOT="$(WORKSPACE_ROOT)" scripts/bootstrap-workspace.sh
