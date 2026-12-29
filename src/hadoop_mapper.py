#!/usr/bin/env python3
"""Hadoop Streaming mapper: CSV line -> campaign|platform <TAB> five numbers."""
import sys

for line in sys.stdin:
    c = line.rstrip("\n").split(",")
    if len(c) == 12 and c[0] != "date":          # skip the header
        print(f"{c[1]}|{c[2]}\t{','.join(c[3:8])}")
