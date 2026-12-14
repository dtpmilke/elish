#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hard checks for the generated S1/S2/S3 images."""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lpi_tool

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out",
                    "d2-zf0-ur20-lpi-base.aml")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# expected Flags per short state name; CPU C1..C4 apply to all 8 CPUs
EXPECT = {
    "S1": {"C1": 1, "C2": 0, "C3": 1, "C4": 0, "D2": 1, "D4": 0, "DRIPS": 0},
    "S2": {"C1": 1, "C2": 0, "C3": 1, "C4": 1, "D2": 1, "D4": 1, "DRIPS": 0},
    "S3": {"C1": 1, "C2": 0, "C3": 1, "C4": 1, "D2": 0, "D4": 1, "DRIPS": 1},
}


def short(name):
    return name.rsplit(".", 1)[-1]


def main():
    d0 = open(BASE, "rb").read()
    lpis0 = lpi_tool.find_lpis(d0)
    states0 = [st for lpi in lpis0 for st in lpi["states"]]
    print("base: len=%d sha1=%s states=%d" % (
        len(d0), hashlib.sha1(d0).hexdigest(), len(states0)))
    assert len(d0) == int.from_bytes(d0[4:8], "little")
    assert sum(d0) & 0xFF == 0

    for profile, expect in EXPECT.items():
        path = os.path.join(OUT, "d2-zf0-ur20-lpi-%s.aml" % profile)
        d = open(path, "rb").read()
        lpis = lpi_tool.find_lpis(d)
        states = [st for lpi in lpis for st in lpi["states"]]
        assert len(d) == len(d0), (profile, "length")
        assert int.from_bytes(d[4:8], "little") == len(d), (profile, "header len")
        assert sum(d) & 0xFF == 0, (profile, "checksum")
        assert [x["name"] for x in states] == [x["name"] for x in states0], profile
        for a, b in zip(states0, states):
            assert (a["min_residency"], a["wake_latency"], a["arch_flags"],
                    a["parent"], a["entry"]) == (
                    b["min_residency"], b["wake_latency"], b["arch_flags"],
                    b["parent"], b["entry"]), (profile, a["name"], "non-flag field")
            want = expect[short(b["name"])]
            assert b["flags"] == want, (profile, b["name"], b["flags"], want)
        expected_offsets = {st["flags_off"] for st, st0 in zip(states, states0)
                            if st["flags"] != st0["flags"]}
        diff = {i for i, (a, b) in enumerate(zip(d0, d)) if a != b}
        assert diff == expected_offsets | {9}, (
            profile, "unexpected diff", sorted(diff ^ (expected_offsets | {9}))[:10])
        print("%s: OK sha1=%s checksum=0x%02X diff=%d (flags=%d + checksum)" % (
            profile, hashlib.sha1(d).hexdigest(), d[9], len(diff),
            len(expected_offsets)))


if __name__ == "__main__":
    main()
