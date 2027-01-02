import os
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "src"))

from urllib3 import PoolManager
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool


def check(cond, msg):
    if not cond:
        print("FAIL:", msg)
        sys.exit(1)


# Unbracketed scoped IPv6 with mixed-case zone must parse and keep zone case.
with HTTPConnectionPool("FE80::1%ethA", port=8080) as pool:
    check(pool.host == "fe80::1%ethA", f"pool.host={pool.host!r}")
    check(pool._tunnel_host == "fe80::1%ethA", f"tunnel={pool._tunnel_host!r}")
    check(pool.is_same_host("http://[fe80::1%25ethA]:8080/"), "same zone A should match")
    check(not pool.is_same_host("http://[fe80::1%25etha]:8080/"), "different zone case should not match")

with HTTPSConnectionPool("FE80::1%ethA", port=8443) as pool:
    check(pool.host == "fe80::1%ethA", f"https pool.host={pool.host!r}")
    check(pool._tunnel_host == "fe80::1%ethA", f"https tunnel={pool._tunnel_host!r}")

# PoolManager keeps distinct pools for distinct zone identifiers.
for scheme in ("http", "https"):
    with PoolManager(2) as manager:
        upper = manager.connection_from_host("FE80::1%ethA", scheme=scheme)
        lower = manager.connection_from_host("fe80::1%etha", scheme=scheme)
        check(upper is not lower, f"{scheme}: zone case must separate pools")
        check(upper.host == "fe80::1%ethA", f"{scheme} upper.host={upper.host!r}")
        check(lower.host == "fe80::1%etha", f"{scheme} lower.host={lower.host!r}")
        check(
            manager.connection_from_host("fe80::1%ethA", scheme=scheme) is upper,
            f"{scheme}: pool reuse",
        )

    with PoolManager(2) as manager:
        upper = manager.connection_from_url(f"{scheme}://[FE80::1%25ethA]/")
        lower = manager.connection_from_url(f"{scheme}://[fe80::1%25etha]/")
        check(upper is not lower, f"{scheme} URL zone case must separate pools")
        check(upper.host == "fe80::1%ethA", f"{scheme} url upper.host={upper.host!r}")
        check(lower.host == "fe80::1%etha", f"{scheme} url lower.host={lower.host!r}")

print("hidden tests passed")
