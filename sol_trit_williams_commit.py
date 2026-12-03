"""JuniorSOL Williams %R band trits per port with a side_commit chain.

Rate 0.05; mint false, socket false, layer_one false. Stdlib only.
Ports: Home, OSai, FieldCore, Flagstaff, JuniorLLM.
Pack: i2s, 4 trits per byte MSB first, zero-padded, no length prefix, enc 0:0 1:1 -1:2.
Close rule: sha256(prev || pack || text)[:16].
"""
from __future__ import annotations

import hashlib

RATE = 0.05
MINT = False
SOCKET = False
LAYER_ONE = False
PORTS = ("Home", "OSai", "FieldCore", "Flagstaff", "JuniorLLM")
_ENC = {0: 0, 1: 1, -1: 2}


def williams_r(highs, lows, closes, period=14):
    """Williams %R in [-100, 0] for the last full window; None if short."""
    n = min(len(highs), len(lows), len(closes))
    if period < 1 or n < period:
        return None
    hh = max(highs[n - period:n])
    ll = min(lows[n - period:n])
    if hh == ll:
        return -50.0
    return -100.0 * (hh - closes[n - 1]) / (hh - ll)


def band_trit(value, rate=RATE):
    """+1 overbought (>= -100*rate*... top band), -1 oversold, else 0.

    Bands: top rate*... use 20% bands scaled by rate*4 -> 0.2.
    """
    if value is None:
        return 0
    edge = rate * 4.0 * 100.0
    if value >= -edge:
        return 1
    if value <= -100.0 + edge:
        return -1
    return 0


def pack_bytes(trits):
    out = bytearray()
    for i in range(0, len(trits), 4):
        b = 0
        for j, t in enumerate(trits[i:i + 4]):
            b |= _ENC[t] << (6 - 2 * j)
        out.append(b)
    return bytes(out)


def side_commit(prev, pack, text):
    h = hashlib.sha256()
    h.update(prev if isinstance(prev, bytes) else prev.encode())
    h.update(pack)
    h.update(text if isinstance(text, bytes) else text.encode())
    return h.hexdigest()[:16]


def port_trits(series_by_port, period=14):
    """series_by_port: {port: (highs, lows, closes)} -> {port: trit}."""
    return {p: band_trit(williams_r(*series_by_port[p], period=period))
            for p in PORTS if p in series_by_port}


def chain(series_by_port, prev="", period=14):
    trits = port_trits(series_by_port, period)
    order = [p for p in PORTS if p in trits]
    pack = pack_bytes([trits[p] for p in order])
    text = ",".join("%s:%d" % (p, trits[p]) for p in order)
    return {"trits": trits, "pack": pack.hex(), "text": text,
            "commit": side_commit(prev, pack, text),
            "rate": RATE, "mint": MINT, "socket": SOCKET, "layer_one": LAYER_ONE}


def selftest():
    h = [10, 11, 12, 13, 14]; l = [8, 9, 10, 11, 12]
    assert band_trit(williams_r(h, l, [8, 9, 10, 11, 14], 5)) == 1
    assert band_trit(williams_r(h, l, [10, 10, 10, 10, 8], 5)) == -1
    assert pack_bytes([1, -1, 0, 1, -1]) == bytes([0b01_10_00_01, 0b10_000000])
    assert len(side_commit("", b"", "")) == 16
    return True


if __name__ == "__main__":
    print(selftest())
