#!/usr/bin/env python3
"""Read-only summaries for Undugu Vero workspace isolation checks."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


def _is_mapping(value: Any) -> bool:
    return isinstance(value, dict)


def _safe_identifier(value: Any) -> str | None:
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", value):
        return value
    return None


def _port_number(value: Any) -> int | None:
    try:
        port = int(value)
    except (TypeError, ValueError):
        return None
    return port if 1 <= port <= 65535 else None


def summarize_compose(
    config: Any,
    *,
    expected_project: str,
    expected_database: str | None = None,
) -> dict[str, Any]:
    if not _is_mapping(config) or not _is_mapping(config.get("services")):
        return {
            "status": "UNKNOWN",
            "project": None,
            "services": [],
            "expected_project": expected_project,
        }

    project = _safe_identifier(config.get("name"))
    volumes_config = config.get("volumes") if _is_mapping(config.get("volumes")) else {}
    services: list[dict[str, Any]] = []
    malformed = False
    for raw_name, service in sorted(config["services"].items()):
        name = _safe_identifier(raw_name)
        if name is None or not _is_mapping(service):
            malformed = True
            continue
        environment = service.get("environment")
        environment = environment if _is_mapping(environment) else {}
        database = _safe_identifier(environment.get("POSTGRES_DB"))
        ports = []
        for item in service.get("ports") or []:
            if not _is_mapping(item):
                malformed = True
                continue
            published = _port_number(item.get("published"))
            target = _port_number(item.get("target"))
            if published is None or target is None:
                malformed = True
                continue
            ports.append({
                "host_ip": _safe_identifier(item.get("host_ip")) or item.get("host_ip"),
                "published": published,
                "target": target,
                "protocol": item.get("protocol") if item.get("protocol") in {"tcp", "udp"} else "tcp",
            })
        service_volumes = []
        for mount in service.get("volumes") or []:
            if not _is_mapping(mount) or mount.get("type") not in {None, "volume"}:
                continue
            logical = _safe_identifier(mount.get("source"))
            if logical is None:
                continue
            volume_definition = volumes_config.get(logical, {})
            actual = _safe_identifier(volume_definition.get("name")) if _is_mapping(volume_definition) else None
            service_volumes.append({"logical": logical, "actual": actual or logical})
        container_name = _safe_identifier(service.get("container_name"))
        services.append({
            "name": name,
            "container_name": container_name,
            "database": database,
            "ports": sorted(ports, key=lambda item: (item["published"], item["target"])),
            "volumes": service_volumes,
        })

    status = "UNKNOWN"
    if project is not None and not malformed:
        status = "PASSED" if project == expected_project else "FAILED"
        if expected_database is not None:
            if any(service["database"] == expected_database for service in services):
                if status == "PASSED":
                    status = "PASSED"
            else:
                status = "FAILED"
    return {
        "status": status,
        "project": project,
        "expected_project": expected_project,
        "services": services,
    }


def extract_configured_ports(
    *,
    compose_summaries: list[dict[str, Any]],
    root_makefile: str,
    android_helper: str,
    package_scripts: list[tuple[str, dict[str, Any]]],
    adb_server_port: int | None = None,
) -> list[dict[str, Any]]:
    sources: dict[int, set[str]] = {}
    protected: set[int] = set()

    def add(port: Any, source: str, *, is_protected: bool = False) -> None:
        number = _port_number(port)
        if number is None:
            return
        sources.setdefault(number, set()).add(source)
        if is_protected:
            protected.add(number)

    for summary in compose_summaries:
        project = _safe_identifier(summary.get("project")) or "unknown"
        for service in summary.get("services", []):
            if not _is_mapping(service):
                continue
            service_name = _safe_identifier(service.get("name")) or "unknown"
            is_protected = service.get("database") == "uvse_e2e"
            for item in service.get("ports", []):
                if _is_mapping(item):
                    add(
                        item.get("published"),
                        f"compose:{project}/{service_name}",
                        is_protected=is_protected,
                    )

    api_port_patterns = (
        re.compile(r"\bUVSE_API_PORT\s*(?:\?=|:=|=)\s*(\d{1,5})\b"),
        re.compile(r"\$\$?\{UVSE_API_PORT:-([0-9]{1,5})\}"),
    )
    for text in (root_makefile, android_helper):
        for pattern in api_port_patterns:
            for match in pattern.finditer(text):
                add(match.group(1), "UVSE API default")
    for line in root_makefile.splitlines():
        match = re.search(r"\bu\.port\s*==\s*(\d{1,5})\b", line)
        if match and ("database" in line.lower() or "PostgreSQL port" in line):
            add(match.group(1), "guarded disposable PostgreSQL test")

    for app in ("client", "admin"):
        match = re.search(rf"\b{app}\)\s*echo\s+(\d{{1,5}})", android_helper)
        if match:
            label = "Client" if app == "client" else "Admin"
            add(match.group(1), f"Android Metro {label}")

    for line in android_helper.splitlines():
        if "reverse " not in line or line.lstrip().startswith("reverse()"):
            continue
        if "reverse --remove " in line:
            continue
        for value in re.findall(r"\b\d{2,5}\b", line):
            add(value, "Android ADB reverse")
    if adb_server_port is not None:
        add(adb_server_port, "Android ADB server")

    port_pattern = re.compile(r"(?:--port(?:=|\s+)|(?:^|\s)PORT=)(\d{1,5})\b")
    for path, scripts in package_scripts:
        for script in scripts.values():
            if not isinstance(script, str):
                continue
            for match in port_pattern.finditer(script):
                add(match.group(1), f"package:{path}")

    return [
        {
            "port": port,
            "sources": sorted(port_sources),
            "protected": port in protected,
        }
        for port, port_sources in sorted(sources.items())
    ]


def parse_listening_ports(ss_output: str) -> list[int]:
    ports: set[int] = set()
    for line in ss_output.splitlines():
        fields = line.split()
        if len(fields) < 4:
            continue
        local_endpoint = fields[3]
        try:
            port = int(local_endpoint.rsplit(":", 1)[1])
        except (IndexError, ValueError):
            continue
        if 1 <= port <= 65535:
            ports.add(port)
    return sorted(ports)


def classify_ports(
    *,
    configured_ports: list[dict[str, Any]],
    occupied_ports: list[int],
    protected_runtime_confirmed: bool | None,
) -> dict[str, Any]:
    merged: dict[int, dict[str, Any]] = {}
    for item in configured_ports:
        if not _is_mapping(item):
            continue
        port = _port_number(item.get("port"))
        if port is None:
            continue
        row = merged.setdefault(port, {"port": port, "sources": set(), "protected": False})
        row["sources"].update(source for source in item.get("sources", []) if isinstance(source, str))
        row["protected"] = row["protected"] or item.get("protected") is True

    occupied = {_port_number(port) for port in occupied_ports}
    occupied.discard(None)
    results = []
    failed = False
    unknown = False
    for port, row in sorted(merged.items()):
        is_occupied = port in occupied
        if row["protected"] and is_occupied:
            if protected_runtime_confirmed is True:
                state = "PROTECTED_OCCUPIED"
            elif protected_runtime_confirmed is False:
                state = "CONFLICT"
                failed = True
            else:
                state = "UNKNOWN"
                unknown = True
        elif row["protected"]:
            state = "PROTECTED_FREE"
        elif is_occupied:
            state = "OCCUPIED"
        else:
            state = "FREE"
        results.append({
            "port": port,
            "sources": sorted(row["sources"]),
            "protected": row["protected"],
            "state": state,
        })

    configured_numbers = set(merged)
    # Linux's default ephemeral client-port range is dynamic; only report
    # explicit workspace allocations and non-ephemeral unallocated listeners.
    unallocated = sorted(
        port for port in occupied
        if port not in configured_numbers and not 32768 <= port <= 60999
    )
    status = "FAILED" if failed else "UNKNOWN" if unknown else "PASSED"
    return {"status": status, "configured": results, "unallocated": unallocated}


def parse_graph_repositories(output: str) -> set[str]:
    roots: set[str] = set()
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith("/"):
            continue
        root = line.split("  (", 1)[0].strip()
        roots.add(str(Path(root).resolve(strict=False)))
    return roots


def summarize_graph_status(
    response: Any,
    *,
    expected_sha: str,
    registered: bool | None,
) -> dict[str, Any]:
    if registered is False:
        return {
            "status": "FAILED",
            "registered": False,
            "expected_sha": expected_sha,
            "indexed_sha": None,
            "current_sha": None,
        }
    if registered is None or not _is_mapping(response):
        return {
            "status": "UNKNOWN",
            "registered": registered,
            "expected_sha": expected_sha,
            "indexed_sha": None,
            "current_sha": None,
        }
    indexed_sha = response.get("built_at_commit")
    current_sha = response.get("current_sha")
    if not isinstance(indexed_sha, str) or not isinstance(current_sha, str):
        status = "UNKNOWN"
    else:
        status = "PASSED" if indexed_sha == expected_sha and current_sha == expected_sha else "FAILED"
    return {
        "status": status,
        "registered": True,
        "expected_sha": expected_sha,
        "indexed_sha": indexed_sha,
        "current_sha": current_sha,
        "branch": response.get("built_on_branch") if isinstance(response.get("built_on_branch"), str) else None,
    }


def _labels(value: Any) -> dict[str, str]:
    if _is_mapping(value):
        return {str(key): str(item) for key, item in value.items()}
    if not isinstance(value, str):
        return {}
    result = {}
    for entry in value.split(","):
        if "=" in entry:
            key, item = entry.split("=", 1)
            result[key] = item
    return result


def _host_ports(value: Any) -> list[int]:
    if not isinstance(value, str):
        return []
    return sorted({int(match) for match in re.findall(r":(\d+)->", value) if _port_number(match)})


def summarize_docker_metadata(
    *,
    containers: Any,
    volumes: Any,
    expected_project: str,
    protected_container_name: str | None,
    protected_port: int | None,
    protected_volume_name: str | None,
) -> dict[str, Any]:
    if not isinstance(containers, list) or not isinstance(volumes, list):
        return {
            "status": "UNKNOWN",
            "containers": [],
            "protected_runtime_confirmed": None,
            "protected_volume_present": None,
        }
    expected_container = _safe_identifier(protected_container_name)
    expected_port = _port_number(protected_port)
    expected_volume = _safe_identifier(protected_volume_name)
    relevant = []
    protected_runtime = False
    for item in containers:
        if not _is_mapping(item):
            continue
        labels = _labels(item.get("Labels"))
        project = labels.get("com.docker.compose.project")
        service = labels.get("com.docker.compose.service")
        if project != expected_project:
            continue
        raw_name = item.get("Names") or item.get("Name") or ""
        name = raw_name.lstrip("/") if isinstance(raw_name, str) else ""
        state_text = str(item.get("State") or item.get("Status") or "").lower()
        running = state_text == "running" or state_text.startswith("up ")
        state = "running" if running else "stopped" if state_text else "unknown"
        host_ports = _host_ports(item.get("Ports"))
        relevant.append({
            "name": _safe_identifier(name),
            "service": _safe_identifier(service),
            "state": state,
            "host_ports": host_ports,
        })
        if (
            name == expected_container
            and service == "postgres"
            and running
            and expected_port in host_ports
            and expected_port is not None
        ):
            protected_runtime = True

    volume_names = {
        item.get("Name") for item in volumes
        if _is_mapping(item) and isinstance(item.get("Name"), str)
    }
    protected_volume_present = expected_volume in volume_names if expected_volume else None
    status = "UNKNOWN" if protected_volume_present is None else "PASSED" if protected_volume_present else "FAILED"
    protected_runtime_confirmed = protected_runtime and protected_volume_present is True
    return {
        "status": status,
        "containers": sorted(relevant, key=lambda item: (item["name"] or "", item["service"] or "")),
        "protected_container_name": expected_container,
        "protected_runtime_confirmed": protected_runtime_confirmed,
        "protected_volume_name": expected_volume,
        "protected_volume_present": protected_volume_present,
    }


def _load_stdin() -> Any:
    try:
        return json.load(sys.stdin)
    except (json.JSONDecodeError, OSError):
        return None


def _read_json_lines(raw: str) -> list[dict[str, Any]]:
    rows = []
    for line in raw.splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if _is_mapping(value):
            rows.append(value)
    return rows


def _docker_snapshot() -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
    try:
        containers = subprocess.run(
            ["docker", "ps", "-a", "--format", "{{json .}}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
        volumes = subprocess.run(
            ["docker", "volume", "ls", "--format", "{{json .}}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return _read_json_lines(containers.stdout), _read_json_lines(volumes.stdout)


def _read_package_scripts(paths: list[str]) -> list[tuple[str, dict[str, Any]]]:
    result = []
    for raw_path in paths:
        path = Path(raw_path)
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        scripts = value.get("scripts") if _is_mapping(value) else None
        if isinstance(scripts, dict):
            result.append((raw_path, scripts))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    compose_parser = subparsers.add_parser("compose")
    compose_parser.add_argument("--expected-project", required=True)
    compose_parser.add_argument("--expected-database")
    ports_parser = subparsers.add_parser("ports")
    ports_parser.add_argument("--compose-summary", action="append", default=[])
    ports_parser.add_argument("--root-makefile", required=True)
    ports_parser.add_argument("--android-helper", required=True)
    ports_parser.add_argument("--package", action="append", default=[])
    ports_parser.add_argument("--adb-server-port", type=int)
    graph_parser = subparsers.add_parser("graph-status")
    graph_parser.add_argument("--expected-sha", required=True)
    graph_parser.add_argument("--registered", choices=("yes", "no", "unknown"), required=True)
    docker_parser = subparsers.add_parser("docker")
    docker_parser.add_argument("--expected-project", required=True)
    docker_parser.add_argument("--protected-container-name")
    docker_parser.add_argument("--protected-port", type=int)
    docker_parser.add_argument("--protected-volume-name")
    classify_parser = subparsers.add_parser("classify-ports")
    classify_parser.add_argument("--protected-runtime", choices=("yes", "no", "unknown"), required=True)
    subparsers.add_parser("graph-repositories")
    args = parser.parse_args()

    if args.command == "compose":
        result = summarize_compose(
            _load_stdin(),
            expected_project=args.expected_project,
            expected_database=args.expected_database,
        )
    elif args.command == "ports":
        compose_summaries = []
        for raw in args.compose_summary:
            try:
                value = json.loads(raw)
            except json.JSONDecodeError:
                value = None
            if _is_mapping(value):
                compose_summaries.append(value)
        try:
            makefile = Path(args.root_makefile).read_text(encoding="utf-8")
            android_helper = Path(args.android_helper).read_text(encoding="utf-8")
        except OSError:
            result = {"status": "UNKNOWN", "configured": []}
        else:
            result = {
                "status": "PASSED",
                "configured": extract_configured_ports(
                    compose_summaries=compose_summaries,
                    root_makefile=makefile,
                    android_helper=android_helper,
                    package_scripts=_read_package_scripts(args.package),
                    adb_server_port=args.adb_server_port,
                ),
            }
    elif args.command == "graph-status":
        registered = {"yes": True, "no": False, "unknown": None}[args.registered]
        result = summarize_graph_status(
            _load_stdin(),
            expected_sha=args.expected_sha,
            registered=registered,
        )
    elif args.command == "classify-ports":
        data = _load_stdin()
        runtime = {"yes": True, "no": False, "unknown": None}[args.protected_runtime]
        result = classify_ports(
            configured_ports=data.get("configured_ports", []) if _is_mapping(data) else [],
            occupied_ports=(
                parse_listening_ports(data.get("ss_output", ""))
                if _is_mapping(data) and isinstance(data.get("ss_output"), str)
                else []
            ),
            protected_runtime_confirmed=runtime,
        )
    elif args.command == "graph-repositories":
        try:
            output = sys.stdin.read()
        except OSError:
            output = ""
        result = sorted(parse_graph_repositories(output))
    else:
        snapshot = _docker_snapshot()
        if snapshot is None:
            result = {
                "status": "UNKNOWN",
                "containers": [],
                "protected_runtime_confirmed": None,
                "protected_volume_present": None,
            }
        else:
            result = summarize_docker_metadata(
                containers=snapshot[0],
                volumes=snapshot[1],
                expected_project=args.expected_project,
                protected_container_name=args.protected_container_name,
                protected_port=args.protected_port,
                protected_volume_name=args.protected_volume_name,
            )
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
