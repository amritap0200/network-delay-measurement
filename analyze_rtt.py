#!/usr/bin/env python3
"""
RTT Analysis Script
Parses ping output from delay_results.txt and prints statistics.
Author: Aniyath Amrita Pradeep | PES2UG24CS919
"""

import re
import sys
import statistics


def parse_ping_block(lines):
    """Extract individual RTT values from a block of ping output."""
    rtts = []
    for line in lines:
        # Match lines like: 64 bytes from 10.0.0.2: icmp_seq=1 ttl=64 time=2.45 ms
        match = re.search(r'time=([\d.]+)\s*ms', line)
        if match:
            rtts.append(float(match.group(1)))
    return rtts


def analyze_file(filename="delay_results.txt"):
    try:
        with open(filename) as f:
            content = f.read()
    except FileNotFoundError:
        print(f"File {filename} not found. Run measure_delay.sh first.")
        sys.exit(1)

    # Split into scenario blocks
    blocks = re.split(r'=== (.*?) ===', content)
    # blocks[0] = header, then alternating: title, content

    scenarios = []
    for i in range(1, len(blocks) - 1, 2):
        title   = blocks[i].strip()
        body    = blocks[i + 1]
        rtts    = parse_ping_block(body.split('\n'))
        scenarios.append((title, rtts))

    print("\n" + "=" * 60)
    print("RTT ANALYSIS REPORT")
    print("=" * 60)

    for title, rtts in scenarios:
        if not rtts:
            print(f"\n[{title}] — no RTT data found")
            continue

        print(f"\n[{title}]")
        print(f"  Samples       : {len(rtts)}")
        print(f"  Min RTT       : {min(rtts):.3f} ms")
        print(f"  Max RTT       : {max(rtts):.3f} ms")
        print(f"  Avg RTT       : {statistics.mean(rtts):.3f} ms")
        print(f"  Std deviation : {statistics.stdev(rtts):.3f} ms  "
              f"(delay variation/jitter)")
        print(f"  Median RTT    : {statistics.median(rtts):.3f} ms")

    # Comparison across scenarios
    if len(scenarios) >= 2:
        print("\n" + "=" * 60)
        print("COMPARISON ACROSS PATHS")
        print("=" * 60)
        for i, (t1, r1) in enumerate(scenarios[:3]):
            for t2, r2 in scenarios[i + 1:3]:
                if r1 and r2:
                    diff = abs(statistics.mean(r1) - statistics.mean(r2))
                    print(f"  {t1[:30]:30s}  vs  {t2[:30]:30s}")
                    print(f"  Average difference: {diff:.3f} ms\n")


if __name__ == '__main__':
    analyze_file()
