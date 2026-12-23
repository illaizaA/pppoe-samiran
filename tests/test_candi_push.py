import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

import importlib.util
from candi_push import CandiBatch


class CandiTest(unittest.TestCase):
    def test_upload(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, MIKROTIK_CANDIPETAK_PUSH_TOKEN="test"):
            os.environ["PPPOE_ROOT"] = tmp
            spec = importlib.util.spec_from_file_location("app", Path(__file__).resolve().parents[1] / "app.py")
            app = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(app)
            assert app.ROOT_DIR == Path(tmp)
            paths = {k: Path(tmp) / k for k in ("USER_PPPOES_FILE", "PPPOES_TEMP_FILE",
                     "USER_TEMP_FILE", "ROUTER_HEALTH_FILE", "HISTORY_FILE")}
            with patch.multiple(app, **paths, MIKROTIK_API_TOKEN="main", _candi=CandiBatch(),
                                observe_connections=Mock(), observe_status_snapshot=Mock(),
                                global_history_buffer=[], BLACKLIST_PREFIXES=()):
                client = app.app.test_client()
                initial = [dict(user="a", router="S", source_router_key="samiran", status="ONLINE"),
                           dict(user="b", router="Area B", source_router_key="candipetak", status="OFFLINE")]
                app._atomic_write_json(app.USER_PPPOES_FILE, initial)
                meta = dict(router_key="candipetak", router_identity="CP", epoch=int(time.time()), total=3)
                def send(offset, rows=None, token="test"):
                    data = dict(meta, offset=offset)
                    if rows is None:
                        data["snapshot_complete"] = True
                    else:
                        data["pppoe"] = rows
                    return client.post("/api/update-pppoe" if rows is None else "/api/sync-user",
                                       headers={"X-Candi-Token": token}, json=data)
                first = [dict(user="a", status="OFFLINE"), dict(user="b", status="ONLINE")]
                last = [dict(user="001", status="OFFLINE")]
                self.assertEqual(send(0, first, "invalid").status_code, 401)
                self.assertEqual(send(0, first).status_code, 200)
                self.assertEqual(send(2).status_code, 400)
                self.assertEqual(app._read_json(app.USER_PPPOES_FILE, []), initial)
                self.assertEqual(send(2, last).status_code, 200)
                self.assertEqual(send(3).json["report"]["conflicts"], 1)
                a, b, c = app._read_json(app.USER_PPPOES_FILE, [])
                self.assertEqual(a["status"], "ONLINE")
                self.assertEqual((b["router"], b["status"]), ("Area B", "ONLINE"))
                self.assertEqual(c["user"], "001")
                self.assertEqual(send(3).status_code, 400)
                def upload(kind, rows, stamp, identity="CP", complete=True):
                    path = "/api/sync-user" if kind == "secrets" else "/api/update-pppoe"
                    payload = dict(meta, kind=kind, total=len(rows), offset=0, epoch=stamp,
                                   router_identity=identity)
                    def post():
                        return client.post(path, json=payload, headers={"X-Candi-Token": "test"})
                    for start in range(0, len(rows), 40):
                        payload.update(offset=start, pppoe=rows[start:start+40])
                        self.assertEqual(post().json["status"], "staged")
                    if complete:
                        payload.pop("pppoe", None)
                        payload.update(offset=len(rows), snapshot_complete=True)
                        return post()
                self.assertEqual(client.post("/api/update-pppoe", json=dict(meta, kind="active"),
                                             headers={"X-API-Token": "main"}).status_code, 401)
                now = meta["epoch"]
                self.assertEqual(upload("active", [], now+1).status_code, 400)
                accounts = [dict(user=str(i), status="OFFLINE") for i in range(81)] + last
                self.assertEqual(upload("secrets", accounts, now).json["accounts"], 82)
                self.assertEqual(upload("secrets", accounts, now).status_code, 400)
                self.assertEqual(upload("active", [], now+1, "other").status_code, 400)
                online = [dict(user="001", status="ONLINE", ip="192.0.2.1")]
                upload("active", online, now+1, complete=False)
                self.assertEqual(app._read_json(app.USER_PPPOES_FILE, [])[2]["status"], "OFFLINE")
                report = upload("active", online, now+2).json["report"]
                self.assertEqual((report["online"], report["offline"]), (1, 81))
                self.assertEqual(upload("active", [], now+3).json["report"]["offline"], 82)
                inventory_path = app.DATA_DIR / "candipetak_accounts.json"
                old = app._read_json(inventory_path, {})
                old["collected_at"] = "2020-01-01T00:00:00+00:00"
                app._atomic_write_json(inventory_path, old)
                self.assertEqual(upload("active", [], now+4).status_code, 400)
