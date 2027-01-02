import os
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "src"))

from urllib3 import PoolManager
from urllib3.connectionpool import HTTPConnectionPool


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

# PoolManager keeps distinct pools for distinct zone identifiers.
with PoolManager(2) as manager:
    upper = manager.connection_from_host("FE80::1%ethA", scheme="http")
    lower = manager.connection_from_host("fe80::1%etha", scheme="http")
    check(upper is not lower, "zone case must separate pools")
    check(upper.host == "fe80::1%ethA", f"upper.host={upper.host!r}")
    check(lower.host == "fe80::1%etha", f"lower.host={lower.host!r}")
    check(manager.connection_from_host("fe80::1%ethA", scheme="http") is upper, "pool reuse")

with PoolManager(2) as manager:
    upper = manager.connection_from_url("http://[FE80::1%25ethA]/")
    lower = manager.connection_from_url("http://[fe80::1%25etha]/")
    check(upper is not lower, "URL zone case must separate pools")
    check(upper.host == "fe80::1%ethA", f"url upper.host={upper.host!r}")
    check(lower.host == "fe80::1%etha", f"url lower.host={lower.host!r}")

print("hidden tests passed")
