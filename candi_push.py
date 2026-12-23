"""One ordered upload per physical router, protected by app.DATA_LOCK."""
from datetime import datetime, timezone
import os
import hashlib
import hmac

# The credential itself stays in the private router package. Set the environment
# variable to rotate it, or set it to an empty value to disable this receiver.
DEFAULT_TOKEN_DIGEST = "4dd951a478902732b85f19067ef0874cf5ff87d755da85a7f5af441627498528"


def authorized(value):
    if not value or len(value) > 256:
        return False
    override = os.getenv("MIKROTIK_CANDIPETAK_PUSH_TOKEN")
    if override is not None:
        return hmac.compare_digest(value.encode(), override.strip().encode())
    return hmac.compare_digest(hashlib.sha256(value.encode()).hexdigest(), DEFAULT_TOKEN_DIGEST)



class CandiBatch:
    key = None

    def receive(self, body, finish):
        if not isinstance(body, dict) or body.get("router_key") != "candipetak":
            raise ValueError("Khusus Candipetak")
        identity = body.get("router_identity")
        stamp, offset, total = (body.get(k) for k in ("epoch", "offset", "total"))
        if not isinstance(identity, str) or not identity.strip() or len(identity) > 256:
            raise ValueError("Identitas tidak valid")
        empty = body.get("kind") == "active" and finish and total == 0 and offset == 0
        if any(type(n) is not int for n in (stamp, offset, total)) or not (empty or 0 < total <= 100000):
            raise ValueError("Jumlah atau waktu tidak valid")
        age = datetime.now(timezone.utc).timestamp() - stamp
        if not -30 <= age <= int(os.getenv("MIKROTIK_SNAPSHOT_MAX_AGE_SECONDS", "180")):
            raise ValueError("Periksa waktu router")
        key = identity, stamp, total
        if empty or (not finish and offset == 0):
            self.key, self.rows = key, []
        if self.key != key or offset != len(self.rows):
            raise ValueError("Urutan kiriman salah")
        if not finish:
            part = body.get("pppoe")
            if not isinstance(part, list) or not part or offset + len(part) > total:
                raise ValueError("Ukuran bagian salah")
            for row in part:
                if (not isinstance(row, dict) or set(row) - {"user", "status", "ip", "mac", "uptime"}
                        or not all(isinstance(v, str) and len(v) <= 512 for v in row.values())
                        or not row.get("user") or row.get("status") not in ("ONLINE", "OFFLINE")):
                    raise ValueError("Baris tidak valid")
            self.rows.extend(part)
            return None
        if offset != total or body.get("snapshot_complete") is not True:
            raise ValueError("Kiriman belum lengkap")
        self.key = None
        return dict(source="routeros_push", router_key="candipetak", router_identity=identity,
                    snapshot_type="pppoe_accounts", snapshot_complete=True, pppoe=self.rows,
                    collected_at=datetime.fromtimestamp(stamp, timezone.utc).isoformat())


def combine(snapshot, inventory):
    if not inventory or inventory.get('router_identity') != snapshot['router_identity']:
        raise ValueError("Jalankan sync-user untuk router ini terlebih dahulu")
    age = (datetime.fromisoformat(snapshot['collected_at']) -
           datetime.fromisoformat(inventory['collected_at'])).total_seconds()
    if not -30 <= age <= 3600:
        raise ValueError("Daftar akun kedaluwarsa, ulangi sync-user")
    active = {r['user'] for r in snapshot['pppoe']}
    snapshot['pppoe'].extend(dict(user=u, status='OFFLINE') for u in inventory['users']
                             if u not in active)
    return snapshot
