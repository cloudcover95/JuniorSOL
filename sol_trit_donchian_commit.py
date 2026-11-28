"""JuniorSOL trit Donchian-breakout commit. Pure math: rolling-channel breakout trits per port, chained with side_commit.

Ports: Home, OSai, FieldCore, Flagstaff, JuniorLLM. Hex is a receipt, not an account.
Pack and close rule match sol_trit_side (i2s 2-bit, 0->0, 1->1, -1->2; sha256(prev || pack || text)[:16]).
"""
from __future__ import annotations

import hashlib

RATE = 0.05
MINT = False
SOCKET = False
LAYER_ONE = False

PORTS = ("Home", "OSai", "FieldCore", "Flagstaff", "JuniorLLM")

_ENC = {0: 0, 1: 1, -1: 2}


def pack(trits) -> bytes:
    """Balanced trits as 2-bit i2s codes, MSB first, zero-padded (same layout as sol_trit_side)."""
    acc = bits = 0
    out = bytearray()
    for t in trits:
        if t not in _ENC:
            raise ValueError("trit must be -1, 0 or 1")
        acc = (acc << 2) | _ENC[t]
        bits += 2
        if bits == 8:
            out.append(acc)
            acc = bits = 0
    if bits:
        out.append(acc << (8 - bits))
    return bytes(out)


def side_commit(prev: str, pk: bytes, text: str) -> str:
    """sha256(prev || pack || text)[:16]."""
    return hashlib.sha256(prev.encode() + pk + text.encode()).hexdigest()[:16]


def donchian_trits(series, window: int = 5, band: float = RATE) -> list[int]:
    """Trit per step against the prior window's channel (current value excluded).

    +1 if x > hi + band * (hi - lo), -1 if x < lo - band * (hi - lo), else 0.
    The first `window` steps have no full channel and give 0.
    """
    if window < 1:
        raise ValueError("window must be >= 1")
    xs = [float(x) for x in series]
    out = []
    for i, x in enumerate(xs):
        if i < window:
            out.append(0)
            continue
        w = xs[i - window:i]
        hi, lo = max(w), min(w)
        m = band * (hi - lo)
        out.append(1 if x > hi + m else (-1 if x < lo - m else 0))
    return out


def port_chain(port_series: dict, window: int = 5, prev: str = "0" * 16) -> dict:
    """Commit each port's breakout trits in PORTS order; each commit chains from the last."""
    result = {}
    for port in PORTS:
        if port not in port_series:
            continue
        t = donchian_trits(port_series[port], window)
        pk = pack(t)
        prev = side_commit(prev, pk, port)
        result[port] = {"trits": t, "pack": pk.hex(), "commit": prev}
    return {"ports": result, "close": prev}


if __name__ == "__main__":
    assert donchian_trits([100] * 8) == [0] * 8
    t = donchian_trits([100, 101, 100, 101, 100, 120, 80, 100], 5)
    assert t[:5] == [0] * 5 and t[5] == 1 and t[6] == -1 and t[7] == 0
    assert pack([1, 0, -1, -1, 1, 0, 1]).hex() == "4a44"
    series = {p: [100 + (i + 1) * k * (-1) ** (k // 4) for k in range(14)] for i, p in enumerate(PORTS)}
    a = port_chain(series)
    assert a == port_chain(series) and len(a["close"]) == 16
    assert list(a["ports"]) == list(PORTS)
    assert not (MINT or SOCKET or LAYER_ONE) and RATE == 0.05
    print({"close": a["close"], "ok": True})
