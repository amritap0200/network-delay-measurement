#!/bin/bash
# Network Delay Measurement Script
# Runs inside Mininet CLI via: mininet> h1 bash measure_delay.sh
# Author: Aniyath Amrita Pradeep | PES2UG24CS919

OUTPUT="delay_results.txt"
echo "========================================" > $OUTPUT
echo "Network Delay Measurement Results"       >> $OUTPUT
echo "Date: $(date)"                            >> $OUTPUT
echo "========================================" >> $OUTPUT

echo ""
echo "=== SCENARIO A: Same-switch hosts (h1 -> h2) ==="   >> $OUTPUT
echo "Expected RTT: ~2ms (both on s1)"                     >> $OUTPUT
ping -c 20 10.0.0.2 >> $OUTPUT 2>&1
echo ""                                                     >> $OUTPUT

echo "=== SCENARIO B: Cross-network (h1 -> h3 via s1-s2-s3) ===" >> $OUTPUT
echo "Expected RTT: ~17ms (1+5+10+1ms = 17ms each way = ~34ms RTT)" >> $OUTPUT
ping -c 20 10.0.0.3 >> $OUTPUT 2>&1
echo ""                                                     >> $OUTPUT

echo "=== SCENARIO C: h1 -> h4 (via s1-s2-s3) ===" >> $OUTPUT
ping -c 20 10.0.0.4 >> $OUTPUT 2>&1
echo ""                                              >> $OUTPUT

echo "=== Delay Variation Test (100 pings, h1->h3) ===" >> $OUTPUT
ping -c 100 -i 0.2 10.0.0.3 >> $OUTPUT 2>&1
echo ""                                                   >> $OUTPUT

echo "Results saved to $OUTPUT"
cat $OUTPUT
