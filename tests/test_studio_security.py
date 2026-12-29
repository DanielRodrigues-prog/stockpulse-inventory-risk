"""Independent release-evidence, loopback request and output hardening regressions."""
from dataclasses import asdict
import http.client
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from stockpulse.studio import Studio, PRESETS, EXPECTED_QUALITY_CHECKS, MAX_DASHBOARD_BYTES, make_server


def fixture(config,out,*,progress,mutate=None):
    count=config.skus*config.sites*config.days
    summary={"config":asdict(config),"data_quality":{"checks":dict.fromkeys(EXPECTED_QUALITY_CHECKS,True),
             "raw_rows":count+3,"accepted_rows":count,"rejected_rows":3},"mass_balance_violations":0}
    if mutate:mutate(summary)
    (out/"summary.json").write_text(json.dumps(summary),encoding="utf-8")
    (out/"dashboard.html").write_text("<html><title>QA fixture</title></html>",encoding="utf-8")
    return summary


class TestStudioSecurity(unittest.TestCase):
    def test_incomplete_or_inconsistent_evidence_never_released(self):
        cases=(
            lambda v:v["data_quality"]["checks"].pop("day_bounds"),
            lambda v:v["data_quality"]["checks"].update(unexpected=True),
            lambda v:v["config"].update(seed=9999),
            lambda v:v["config"].update(skus=float(v["config"]["skus"])),
            lambda v:v["data_quality"].update(accepted_rows=1),
            lambda v:v["data_quality"].update(raw_rows=1),
        )
        for modify in cases:
            with self.subTest(modify=modify),tempfile.TemporaryDirectory() as d:
                studio=Studio(Path(d),runner=lambda c,o,progress:fixture(c,o,progress=progress,mutate=modify))
                run_id=studio.start(PRESETS["smoke"]);studio.wait(5)
                result=studio.snapshot()
                self.assertEqual(result["latest"]["state"],"failed")
                self.assertIsNone(result["last_good"])
                self.assertIsNone(studio.dashboard(run_id))

    def test_dashboard_proof_must_remain_untampered_and_size_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            studio=Studio(Path(d),runner=fixture)
            run_id=studio.start(PRESETS["smoke"]);studio.wait(5)
            location=Path(d)/studio.snapshot()["latest"]["folder"]
            valid=studio.dashboard(run_id)
            self.assertIsNotNone(valid)
            for name in ("summary.json","studio_receipt.json"):
                file=location/name; original=file.read_bytes()
                file.write_bytes(original+b" ")
                self.assertIsNone(studio.dashboard(run_id))
                file.write_bytes(original)
                self.assertEqual(studio.dashboard(run_id),valid)
            artifact=location/"dashboard.html"
            with artifact.open("wb") as stream:stream.truncate(MAX_DASHBOARD_BYTES+1)
            self.assertIsNone(studio.dashboard(run_id))
            artifact.write_bytes(valid)
            self.assertEqual(studio.dashboard(run_id),valid)
            if hasattr(os,"mkfifo"):
                artifact.unlink();os.mkfifo(artifact)
                # Separate daemon thread keeps test safe even if regression returns.
                done=threading.Event();values=[]
                def read():
                    values.append(studio.dashboard(run_id));done.set()
                t=threading.Thread(target=read,daemon=True);t.start()
                self.assertTrue(done.wait(1),"FIFO dashboard request blocked")
                self.assertEqual(values,[None])

    def test_thread_creation_failure_does_not_lock_out_future_run(self):
        with tempfile.TemporaryDirectory() as d:
            studio=Studio(Path(d),runner=fixture)
            with patch("stockpulse.studio.threading.Thread.start",side_effect=RuntimeError("injected")):
                with self.assertRaises(OSError):studio.start(PRESETS["smoke"])
            self.assertEqual(studio.snapshot()["latest"]["state"],"failed")
            recovered=studio.start(PRESETS["smoke"]);studio.wait(5)
            self.assertEqual(studio.snapshot()["last_good"]["id"],recovered)

    def test_http_rejects_duplicate_keys_headers_bad_json_before_disk_write(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"new"
            studio=Studio(root,runner=fixture)
            with make_server(studio,0) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                port=server.server_address[1];origin=f"http://127.0.0.1:{port}"
                def raw(body,duplicates=()):
                    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
                    try:
                        conn.putrequest("POST","/api/run")
                        for k,v in (("Origin",origin),("X-Studio-Token",studio.token),
                                    ("Content-Type","application/json"),("Content-Length",str(len(body)))):
                            conn.putheader(k,v)
                        for k,v in duplicates:conn.putheader(k,v)
                        conn.endheaders(body)
                        response=conn.getresponse();response.read();return response.status
                    finally:conn.close()
                try:
                    legitimate=json.dumps(PRESETS["smoke"]).encode()
                    duplicated=legitimate[:-1]+b',"seed":2}'
                    self.assertEqual(raw(duplicated),400)
                    self.assertEqual(raw(b"["*1000+b"]"*1000),400)
                    self.assertEqual(raw(legitimate,[("Content-Length",str(len(legitimate)))]),400)
                    self.assertEqual(raw(legitimate,[("Origin",origin)]),403)
                    self.assertEqual(raw(legitimate,[("Host",f"127.0.0.1:{port}")]),403)
                    self.assertFalse(root.exists())
                    self.assertEqual(raw(legitimate),202)
                    studio.wait(5)
                    self.assertEqual(studio.snapshot()["latest"]["state"],"succeeded")
                finally:
                    server.shutdown();thread.join(5)

    def test_http_worker_cap_recovers_after_idle_connection_closes(self):
        with tempfile.TemporaryDirectory() as d, patch("stockpulse.studio.MAX_HTTP_WORKERS",1):
            studio=Studio(Path(d),runner=fixture)
            with make_server(studio,0) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                port=server.server_address[1]
                slow=socket.create_connection(("127.0.0.1",port),timeout=3)
                try:
                    # Wait until the idle client's worker owns the only slot.
                    stop=time.monotonic()+2
                    while time.monotonic()<stop:
                        if not server.worker_slots.acquire(blocking=False):break
                        server.worker_slots.release();time.sleep(.01)
                    else:self.fail("idle connection did not occupy slot")
                    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
                    try:
                        conn.request("GET","/");self.assertEqual(conn.getresponse().status,503)
                    finally:conn.close()
                    slow.close()
                    stop=time.monotonic()+2
                    while time.monotonic()<stop:
                        if server.worker_slots.acquire(blocking=False):
                            server.worker_slots.release();break
                        time.sleep(.01)
                    else:self.fail("worker slot did not recover")
                    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
                    try:
                        conn.request("GET","/");self.assertEqual(conn.getresponse().status,200)
                    finally:conn.close()
                finally:
                    slow.close();server.shutdown();thread.join(5)


if __name__=="__main__":unittest.main()
