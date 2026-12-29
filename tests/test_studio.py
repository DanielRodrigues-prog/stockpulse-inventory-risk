"""Local scenario studio: validation, isolation, release gates and HTTP entry point."""
import json
from dataclasses import asdict
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from stockpulse.studio import Studio, PRESETS, validate_params, make_server, EXPECTED_QUALITY_CHECKS


def sample_runner(config, out, *, progress):
    """Small deterministic stand-in, only to exercise server release/failure guards."""
    progress("Test pair complete", 1, config.replications)
    count=config.skus*config.sites*config.days
    summary = {"config":asdict(config),"data_quality": {"checks": dict.fromkeys(EXPECTED_QUALITY_CHECKS,True),
              "raw_rows":count+3,"accepted_rows":count,"rejected_rows":3}, "mass_balance_violations": 0}
    (out / "summary.json").write_text(json.dumps(summary))
    (out / "dashboard.html").write_text("<!doctype html><title>Checked result</title>")
    return summary


class StudioTest(unittest.TestCase):
    def test_presets_and_invalid_values_do_not_touch_disk(self):
        for preset in PRESETS.values():
            self.assertEqual(validate_params(preset).seed, 2027)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "not-created"
            studio = Studio(root)
            variants = [
                dict(PRESETS["smoke"], seed=True), dict(PRESETS["smoke"], seed=-1),
                dict(PRESETS["smoke"], skus=61), dict(PRESETS["smoke"], sites=4),
                dict(PRESETS["smoke"], days=366), dict(PRESETS["smoke"], training_days=62),
                dict(PRESETS["smoke"], replications=0), dict(PRESETS["smoke"], replications=9),
                dict(PRESETS["smoke"], output_root="/tmp/escape"), dict(PRESETS["smoke"], skus=1.5),
                {k: v for k, v in PRESETS["smoke"].items() if k != "seed"},
                None,
            ]
            for values in variants:
                with self.subTest(values=values), self.assertRaises(ValueError):
                    studio.start(values)
                self.assertFalse(root.exists())

    def test_root_is_not_a_file_or_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "keep.txt"
            file.write_bytes(b"unchanged")
            with self.assertRaisesRegex(ValueError, "real directory"):
                Studio(file)
            self.assertEqual(file.read_bytes(), b"unchanged")
            target = Path(temp) / "target"
            target.mkdir()
            link = Path(temp) / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "symlink"):
                Studio(link)
            self.assertEqual(list(target.iterdir()), [])

    def test_real_pipeline_smoke_and_prior_good_result_survives_failed_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "studio"
            root.mkdir()
            old = root / "existing-result"
            old.mkdir()
            old_file = old / "dashboard.html"
            old_file.write_bytes(b"previous output")
            studio = Studio(root)
            first = studio.start(PRESETS["smoke"])
            studio.wait(60)
            result = studio.snapshot()
            self.assertEqual(result["latest"]["state"], "succeeded", result)
            self.assertEqual(result["last_good"]["id"], first)
            self.assertEqual(result["latest"]["completed"], 2)
            run_dir = root / result["latest"]["folder"]
            checked = studio.dashboard(first)
            self.assertIn(b"Inventory Intelligence", checked)
            summary = json.loads((run_dir / "summary.json").read_text())
            self.assertEqual(summary["data_quality"]["accepted_rows"], 6 * 2 * 63)
            self.assertTrue(all(summary["data_quality"]["checks"].values()))
            self.assertEqual(summary["mass_balance_violations"], 0)
            self.assertTrue(json.loads((run_dir / "studio_receipt.json").read_text())["checks_passed"])
            self.assertEqual(old_file.read_bytes(), b"previous output")

            def failed(config, out, *, progress):
                (out / "dashboard.html").write_bytes(b"untrusted partial")
                (out / "summary.json").write_text("{}")
                return {"data_quality": {"checks": {"bad": False}}, "mass_balance_violations": 2}

            studio.runner = failed
            second = studio.start(PRESETS["smoke"])
            studio.wait(10)
            failed_state = studio.snapshot()
            self.assertEqual(failed_state["latest"]["state"], "failed")
            self.assertEqual(failed_state["last_good"]["id"], first)
            self.assertIsNone(studio.dashboard(second))
            self.assertEqual(studio.dashboard(first), checked)
            self.assertEqual(old_file.read_bytes(), b"previous output")
            self.assertNotEqual(result["latest"]["folder"], failed_state["latest"]["folder"])
            self.assertFalse((root / failed_state["latest"]["folder"] / "studio_receipt.json").exists())
            self.assertEqual((run_dir / "dashboard.html").read_bytes(), checked)

    def test_busy_and_dashboard_pending_or_symlink_denied(self):
        ready = threading.Event()
        proceed = threading.Event()

        def slow(config, out, *, progress):
            ready.set()
            if not proceed.wait(10):
                raise RuntimeError("Test timed out")
            return sample_runner(config, out, progress=progress)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            studio = Studio(root, runner=slow)
            run_id = studio.start(PRESETS["smoke"])
            try:
                self.assertTrue(ready.wait(5))
                self.assertIsNone(studio.dashboard(run_id))
                with self.assertRaisesRegex(RuntimeError, "already running"):
                    studio.start(PRESETS["smoke"])
                self.assertEqual(len(list(root.iterdir())), 1)
            finally:
                proceed.set()
                studio.wait(10)
            snapshot = studio.snapshot()["latest"]
            self.assertEqual(snapshot["state"], "succeeded")
            file = root / snapshot["folder"] / "dashboard.html"
            outside = root / "outside.html"
            outside.write_text("must not serve")
            file.write_text("modified after checks")
            self.assertIsNone(studio.dashboard(run_id))
            file.unlink()
            try:
                file.symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            self.assertIsNone(studio.dashboard(run_id))

    def test_http_entrypoint_routes_csrf_bounds_and_verified_dashboard(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "studio"
            studio = Studio(root, runner=sample_runner)
            # The real server binds loopback, never 0.0.0.0, on an ephemeral test port.
            with make_server(studio, 0) as server:
                self.assertEqual(server.server_address[0], "127.0.0.1")
                base = f"http://127.0.0.1:{server.server_address[1]}"
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    def request(path, status, payload=None, headers=None):
                        body = None if payload is None else json.dumps(payload).encode()
                        req = Request(base + path, data=body, headers=headers or {})
                        try:
                            with urlopen(req, timeout=4) as response:
                                self.assertEqual(response.status, status)
                                return response.read()
                        except HTTPError as exc:
                            self.assertEqual(exc.code, status)
                            return exc.read()

                    page = request("/", 200)
                    self.assertIn(b"Run synthetic scenario", page)
                    self.assertIn(studio.token.encode(), page)
                    self.assertFalse(root.exists())
                    request("/", 403, headers={"Host": "offsite.example"})
                    request("/api/run", 403, PRESETS["smoke"], {"Content-Type": "application/json"})
                    trusted = {"Content-Type": "application/json", "Origin": base, "X-Studio-Token": studio.token}
                    request("/api/run", 403, PRESETS["smoke"], dict(trusted, Origin="https://evil.example"))
                    request("/api/run", 400, dict(PRESETS["smoke"], days=9999), trusted)
                    request("/api/run", 413, {"x": "z" * 3000}, trusted)
                    self.assertFalse(root.exists())
                    request("/dashboard/nonexistent", 404)
                    run_id = json.loads(request("/api/run", 202, PRESETS["smoke"], trusted))["id"]
                    studio.wait(10)
                    status = json.loads(request("/api/state", 200))
                    self.assertEqual(status["latest"]["state"], "succeeded")
                    self.assertEqual(status["last_good"]["id"], run_id)
                    self.assertIn(b"Checked result", request("/dashboard/" + run_id, 200))
                    request("/dashboard/../outside", 404)
                    request("/summary.json", 404)
                finally:
                    server.shutdown()
                    thread.join(5)
                    studio.wait(10)


if __name__ == "__main__":
    unittest.main()
