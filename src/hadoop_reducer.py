#!/usr/bin/env python3
"""Hadoop Streaming reducer: input arrives sorted by key, so add up each group."""
import sys

current, total = None, [0.0] * 5


def emit():
    if current is not None:
        print(current + "\t" + "\t".join(f"{v:.2f}" for v in total))


for line in sys.stdin:
    key, values = line.rstrip("\n").split("\t")
    if key != current:
        emit()
        current, total = key, [0.0] * 5
    total = [t + float(v) for t, v in zip(total, values.split(","))]
emit()
