from __future__ import annotations

import unittest
from pathlib import Path

from scripts.isolation_helpers import (
    classify_ports,
    extract_configured_ports,
    parse_graph_repositories,
    parse_listening_ports,
    summarize_compose,
    summarize_docker_metadata,
    summarize_graph_status,
)


class WorkspaceIsolationHelperTests(unittest.TestCase):
    def test_compose_summary_keeps_only_project_resource_and_port_metadata(self) -> None:
        result = summarize_compose(
            {
                "name": "uvse-api",
                "services": {
                    "postgres": {
                        "container_name": "uvse-api-e2e-postgres",
                        "environment": {
                            "POSTGRES_DB": "uvse_e2e",
                            "POSTGRES_PASSWORD": "fixture-private-password",
                            "OTHER_TOKEN": "fixture-private-token",
                        },
                        "ports": [
                            {"host_ip": "127.0.0.1", "published": "5546", "target": 5432, "protocol": "tcp"}
                        ],
                        "volumes": [{"type": "volume", "source": "uvse_e2e_pg_data", "target": "/var/lib/postgresql/data"}],
                    }
                },
                "volumes": {"uvse_e2e_pg_data": {"name": "uvse-api_uvse_e2e_pg_data"}},
            },
            expected_project="uvse-api",
            expected_database="uvse_e2e",
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["project"], "uvse-api")
        self.assertEqual(result["services"][0]["database"], "uvse_e2e")
        self.assertEqual(result["services"][0]["ports"][0]["published"], 5546)
        self.assertEqual(
            result["services"][0]["volumes"],
            [{"logical": "uvse_e2e_pg_data", "actual": "uvse-api_uvse_e2e_pg_data"}],
        )
        self.assertNotIn("fixture-private-password", str(result))
        self.assertNotIn("fixture-private-token", str(result))

    def test_compose_missing_data_is_unknown_and_wrong_project_is_failed(self) -> None:
        unavailable = summarize_compose(None, expected_project="uvse-api")
        wrong_project = summarize_compose(
            {"name": "other", "services": {}},
            expected_project="uvse-api",
        )

        self.assertEqual(unavailable["status"], "UNKNOWN")
        self.assertEqual(wrong_project["status"], "FAILED")

    def test_configured_ports_come_from_compose_make_android_and_package_scripts(self) -> None:
        compose = summarize_compose(
            {
                "name": "uvse-api",
                "services": {
                    "postgres": {
                        "environment": {"POSTGRES_DB": "uvse_e2e"},
                        "ports": [{"published": "5546", "target": 5432}],
                        "volumes": [],
                    }
                },
                "volumes": {},
            },
            expected_project="uvse-api",
        )
        ports = extract_configured_ports(
            compose_summaries=[compose],
            root_makefile=(
                "UVSE_API_PORT ?= 8100\n"
                'exec uvicorn --port "$${UVSE_API_PORT:-8100}"\n'
                "assert u.port == 32768, \\\"Refusing unexpected PostgreSQL port\\\"\n"
            ),
            android_helper=(
                'port(){ case "$1" in client) echo 8182;; admin) echo 8181;; esac; }\n'
                'export EXPO_PUBLIC_API_URL="http://127.0.0.1:${UVSE_API_PORT:-8100}"\n'
                'reverse "$id" "$p" "${UVSE_API_PORT:-8100}"\n'
                'adb -s "$id" reverse --remove tcp:8081\n'
                'adb -s "$id" reverse --remove tcp:8082\n'
            ),
            package_scripts=[("uvse-web/apps/admin/package.json", {"dev": "next dev --port 3100"})],
            adb_server_port=5037,
        )
        by_port = {item["port"]: item for item in ports}

        for expected in {3100, 5037, 5546, 8100, 8181, 8182, 32768}:
            self.assertIn(expected, by_port)
        self.assertNotIn(127, by_port)
        for obsolete in {3000, 8000, 8081, 8082, 8101, 8102, 8103}:
            self.assertNotIn(obsolete, by_port)
        self.assertTrue(by_port[5546]["protected"])
        self.assertIn("Android Metro Client", by_port[8182]["sources"])
        self.assertIn("Android Metro Admin", by_port[8181]["sources"])
        self.assertIn("uvse-web/apps/admin/package.json", by_port[3100]["sources"][0])

    def test_android_helper_uses_serial_and_only_cleans_legacy_metro_routes(self) -> None:
        helper = (
            Path(__file__).resolve().parents[1] / "root-files/scripts/android-device.sh"
        ).read_text(encoding="utf-8")

        self.assertIn('reverse "$id" "$p" "${UVSE_API_PORT:-8100}"', helper)
        self.assertIn('reverse "$id" 8181 8182 "${UVSE_API_PORT:-8100}"', helper)
        self.assertIn('adb -s "$id" reverse --remove tcp:8081', helper)
        self.assertIn('adb -s "$id" reverse --remove tcp:8082', helper)
        self.assertNotIn("reverse --remove-all", helper)

    def test_listening_port_parser_handles_ipv4_ipv6_and_ignores_malformed_rows(self) -> None:
        result = parse_listening_ports(
            "LISTEN 0 128 127.0.0.1:5546 0.0.0.0:*\n"
            "LISTEN 0 64 [::1]:5037 [::]:*\n"
            "LISTEN 0 10 malformed endpoint\n"
        )

        self.assertEqual(result, [5037, 5546])

    def test_port_classification_protects_e2e_and_reports_unallocated_listener(self) -> None:
        result = classify_ports(
            configured_ports=[
                {"port": 5546, "sources": ["compose:uvse-api/postgres"], "protected": True},
                {"port": 8182, "sources": ["Android Metro Client"], "protected": False},
            ],
            occupied_ports=[5546, 8182, 5432, 38451],
            protected_runtime_confirmed=True,
        )

        by_port = {item["port"]: item["state"] for item in result["configured"]}
        self.assertEqual(by_port[5546], "PROTECTED_OCCUPIED")
        self.assertEqual(by_port[8182], "OCCUPIED")
        self.assertEqual(result["unallocated"], [5432])
        self.assertEqual(result["status"], "PASSED")

    def test_port_classification_fails_when_protected_database_listener_is_unverified(self) -> None:
        result = classify_ports(
            configured_ports=[{"port": 5546, "sources": ["E2E"], "protected": True}],
            occupied_ports=[5546],
            protected_runtime_confirmed=False,
        )

        self.assertEqual(result["configured"][0]["state"], "CONFLICT")
        self.assertEqual(result["status"], "FAILED")

    def test_graph_registration_and_index_must_match_exact_repository_and_sha(self) -> None:
        repo_root = "/tmp/uvse-api"
        registered = parse_graph_repositories(
            "/tmp/unrelated  (unrelated)\n/tmp/uvse-api  (uvse-api)\n"
        )
        current = "a" * 40
        exact = summarize_graph_status(
            {"built_at_commit": current, "current_sha": current, "built_on_branch": "main"},
            expected_sha=current,
            registered=repo_root in registered,
        )
        stale = summarize_graph_status(
            {"built_at_commit": "b" * 40, "current_sha": current, "built_on_branch": "main"},
            expected_sha=current,
            registered=True,
        )

        self.assertEqual(exact["status"], "PASSED")
        self.assertEqual(stale["status"], "FAILED")
        self.assertEqual(stale["indexed_sha"], "b" * 40)

    def test_graph_unavailable_is_unknown_not_a_pass(self) -> None:
        result = summarize_graph_status(None, expected_sha="a" * 40, registered=None)

        self.assertEqual(result["status"], "UNKNOWN")

    def test_docker_summary_confirms_only_expected_project_and_preserved_volume(self) -> None:
        result = summarize_docker_metadata(
            containers=[
                {
                    "Names": "/uvse-api-e2e-postgres",
                    "Status": "Up 4 hours",
                    "Ports": "127.0.0.1:5546->5432/tcp",
                    "Labels": "com.docker.compose.project=uvse-api,com.docker.compose.service=postgres",
                },
                {
                    "Names": "/private-other-container",
                    "Status": "Up 1 hour",
                    "Ports": "0.0.0.0:9000->80/tcp",
                    "Labels": "com.docker.compose.project=other,com.docker.compose.service=app",
                },
            ],
            volumes=[{"Name": "uvse-api_uvse_e2e_pg_data", "Driver": "local"}],
            expected_project="uvse-api",
            protected_container_name="uvse-api-e2e-postgres",
            protected_port=5546,
            protected_volume_name="uvse-api_uvse_e2e_pg_data",
        )

        self.assertEqual(result["status"], "PASSED")
        self.assertTrue(result["protected_runtime_confirmed"])
        self.assertTrue(result["protected_volume_present"])
        self.assertEqual(len(result["containers"]), 1)
        self.assertNotIn("private-other-container", str(result))

    def test_docker_summary_does_not_confirm_protected_runtime_without_volume(self) -> None:
        result = summarize_docker_metadata(
            containers=[
                {
                    "Names": "/uvse-api-e2e-postgres",
                    "Status": "Up 4 hours",
                    "Ports": "127.0.0.1:5546->5432/tcp",
                    "Labels": "com.docker.compose.project=uvse-api,com.docker.compose.service=postgres",
                }
            ],
            volumes=[],
            expected_project="uvse-api",
            protected_container_name="uvse-api-e2e-postgres",
            protected_port=5546,
            protected_volume_name="uvse-api_uvse_e2e_pg_data",
        )

        self.assertEqual(result["status"], "FAILED")
        self.assertFalse(result["protected_runtime_confirmed"])


if __name__ == "__main__":
    unittest.main()
