from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine_releases


class ReleaseReportTest(unittest.TestCase):
    def report(self, version):
        return [{
            "engine": "jsc-default",
            "machine_id": "release-linux-amd64",
            "version": version,
            "total": 1,
            "passed": 1,
            "failed": 0,
            "unsupported": 0,
            "cases": {"mvp": {"status": "pass"}},
        }]

    def check(self, reports, policy="webkitgtk-release-archive"):
        return engine_releases.check_report(
            reports, "jsc-default", "release-linux-amd64", ["mvp"],
            {"policy": policy, "version": "2.54.5"},
        )

    def test_release_archive_reports_expected_version(self):
        _, counts = self.check(self.report("WebKitGTK 2.54.5 (328913@main)"))
        self.assertEqual(counts, {"pass": 1})

    def test_older_or_prefix_matching_versions_are_rejected(self):
        for version in ("WebKitGTK 2.52.6", "WebKitGTK 2.54.51"):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "selected version"):
                self.check(self.report(version))

    def test_explicit_host_package_can_use_different_version(self):
        report, _ = self.check(self.report("WebKitGTK 2.52.6"), policy="host-package")
        self.assertEqual(report["version"], "WebKitGTK 2.52.6")

    def test_incomplete_report_is_rejected(self):
        reports = self.report("WebKitGTK 2.54.5")
        reports[0]["cases"] = {}
        with self.assertRaisesRegex(ValueError, "probe IDs"):
            self.check(reports)

    def test_missing_asset_is_preserved_as_a_setup_gap(self):
        release = {"policy": "release", "version": "0.19.0", "upstream": "https://github.com/WasmEdge/WasmEdge"}
        with patch.object(engine_releases, "github_version", return_value=(release, [])):
            selected = engine_releases.resolve("wasmedge", "darwin/amd64", Path("."))
        self.assertEqual(selected["policy"], "no-release-asset")


if __name__ == "__main__":
    unittest.main()
