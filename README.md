# Network Delay Measurement Tool

**Problem 15 | PES2UG24CS919 | Aniyath Amrita Pradeep**  
Course: UE24CS252B – Computer Networks | PES University  
SDN Mininet Simulation Project – Orange Problem

---

## Problem Statement

Design and implement an SDN-based **Network Delay Measurement Tool** using Mininet and a Ryu OpenFlow 1.3 controller. The tool must:

- Measure and analyze latency (RTT) between hosts across different network paths
- Record RTT values from `ping` output
- Compare delays across short vs. long paths to demonstrate path-dependent latency
- Analyze delay variations (jitter/standard deviation) under normal and loaded conditions
- Use explicit OpenFlow flow rules (match–action) installed by the controller on `packet_in` events

---

## Topology Design

```
        h1 (10.0.0.1)    h2 (10.0.0.2)
              \               /
           1ms \           / 1ms
                \         /
                [  s1  ]──────────────────[  s3  ]
               /    \   delay=20ms (long)  /    \
          5ms /      \                    / 10ms  \ 1ms
             /        \                  /          \
        [  s2  ]        ─────────────────        h3 (10.0.0.3)
               \                                      
           10ms \                          h4 (10.0.0.4) ─ 1ms ─ s3
                 \
                [  s3  ]
```

**Formal topology:**

| Component | Details |
|-----------|---------|
| Switches | s1, s2, s3 (OVS, OpenFlow 1.3) |
| Hosts | h1=10.0.0.1, h2=10.0.0.2, h3=10.0.0.3, h4=10.0.0.4 |
| h1, h2 | Connected to s1 (1ms host-switch delay each) |
| h3, h4 | Connected to s3 (1ms host-switch delay each) |
| s1 ↔ s2 | 5ms delay, 100Mbps (short path leg 1) |
| s2 ↔ s3 | 10ms delay, 100Mbps (short path leg 2) |
| s1 ↔ s3 | 20ms delay, 100Mbps (direct/long path for comparison) |
| Controller | Ryu, OpenFlow 1.3, port 6633 |

**Topology justification:**  
The multi-switch triangle design with deliberately different link delays enables meaningful comparison of latency across paths. The short path (s1→s2→s3) adds 15ms of switch-to-switch delay; the direct path (s1→s3) adds 20ms — showing that more hops with lower per-hop delay can beat a direct connection with higher delay. This reflects real-world SDN routing tradeoffs and gives two clearly distinct, explainable test scenarios.

---

## SDN Logic & Flow Rule Design

### Controller: `delay_controller.py`

The Ryu controller implements a **MAC-learning switch** with OpenFlow 1.3 explicit flow rules.

**`packet_in` event handling:**
1. Parse the incoming Ethernet frame to extract `eth_src`, `eth_dst`, `in_port`.
2. Learn: store `mac_to_port[dpid][eth_src] = in_port`.
3. If `eth_dst` is known → install a flow rule, then forward.
4. If `eth_dst` is unknown → flood to all ports.

**Flow rule installation (`_add_flow`):**
```
match  : (in_port, eth_dst)
action : output(out_port)
priority: 10  (learned rules)
priority:  0  (table-miss → send to controller)
idle_timeout : 30s   (rule removed after 30s of no matching traffic)
hard_timeout : 120s  (rule always removed after 120s)
```

The table-miss entry (priority 0, match=*, action=CONTROLLER) is installed on switch connection via `EventOFPSwitchFeatures`. This ensures any unmatched packet triggers `packet_in` so the controller can learn and install rules.

All `packet_in` events and flow installations are logged to `flow_events.csv` with timestamp, dpid, ports, and MACs.

---

## Setup & Execution

### Prerequisites

Ubuntu 20.04/22.04 VM with Mininet already installed. Then:

```bash
# Install Ryu and fix known eventlet compatibility issue
pip3 install ryu --break-system-packages
pip3 install eventlet==0.30.2 --break-system-packages

# Install measurement and capture tools
sudo apt install iperf3 wireshark tshark -y

# Allow Wireshark for non-root user
sudo usermod -aG wireshark $USER
```

### Running the project

**Step 1 — Terminal 1: Start the Ryu controller**

```bash
ryu-manager --ofp-tcp-listen-port 6633 --verbose delay_controller.py
```

Wait until you see the controller listening message before proceeding.

**Step 2 — Terminal 2: Start the Mininet topology**

```bash
sudo python3 topology.py
```

Wait for the `mininet>` prompt.

**Step 3 — Verify connectivity**

```
mininet> nodes
mininet> net
mininet> pingall
```

Expected: 0% packet loss across all host pairs.

---

## Test Scenarios

### Scenario A — Same-switch hosts (baseline low latency)

```
mininet> h1 ping -c 15 10.0.0.2
```

h1 and h2 are both on s1. Round-trip crosses two 1ms host-switch links.  
**Expected RTT: ~4ms**

---

### Scenario B — Cross-switch hosts (higher latency via s1→s2→s3)

```
mininet> h1 ping -c 15 10.0.0.3
```

Packet travels: h1 → s1 → s2 → s3 → h3 and back.  
One-way delay: 1 + 5 + 10 + 1 = 17ms → **Expected RTT: ~34ms**

---

### Delay variation test (100 pings, jitter analysis)

```
mininet> h1 ping -c 100 -i 0.2 10.0.0.3
```

Captures min/avg/max/mdev statistics to analyze jitter.

---

### Normal vs. load scenario (delay under traffic)

Start iperf server on h3, run iperf client from h1, then ping simultaneously:

```
mininet> h3 iperf3 -s &
mininet> h1 iperf3 -c 10.0.0.3 -t 15
```

In a separate xterm (open with `mininet> xterm h1`):

```bash
ping -c 20 10.0.0.3
```

Compare RTT with and without background iperf traffic. RTT under load is expected to be higher and more variable (higher mdev), demonstrating congestion-induced delay variation.

---

### Flow table inspection

```
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s2
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s3
mininet> sh ovs-ofctl -O OpenFlow13 dump-ports s1
```

This shows installed match–action rules, packet counts, byte counts, and idle/hard timeouts — confirming the controller's flow logic is working as intended.

---

### RTT analysis

After running `measure_delay.sh`, analyze the results:

```bash
python3 analyze_rtt.py
```

This parses `delay_results.txt` and prints per-scenario statistics (min, avg, max, stdev, median) plus a cross-path comparison table.

---

## Expected Output Summary

| Test | Path | Expected RTT | Notes |
|------|------|-------------|-------|
| Scenario A | h1 ↔ h2 (s1 only) | ~4ms | Baseline, minimal hops |
| Scenario B | h1 ↔ h3 (s1→s2→s3) | ~34ms | Cross-switch, 3 hops |
| Variation test | h1 ↔ h3, 100 pings | ~34ms avg, low mdev | Stable under light load |
| Load test | h1 ↔ h3, during iperf | >34ms, higher mdev | Congestion-induced jitter |
| iperf throughput | h1 → h3 | ~90–100 Mbps | Near line rate on 100Mbps links |

---

## File Structure

```
network-delay-measurement/
├── topology.py           # Mininet topology with TCLink delays
├── delay_controller.py   # Ryu OpenFlow 1.3 controller (MAC learning + flow rules)
├── measure_delay.sh      # Automated ping measurement script
├── analyze_rtt.py        # RTT statistics and cross-path comparison
├── delay_results.txt     # Raw ping output (generated at runtime)
├── flow_events.csv       # Flow event log from controller (generated at runtime)
├── README.md             # This file
└── screenshots/
    ├── 01_controller_running.png
    ├── 02_topology_start.png
    ├── 03_pingall.png
    ├── 04_scenario_a_ping.png
    ├── 05_scenario_b_ping.png
    ├── 06_delay_variation.png
    ├── 07_flow_tables.png
    ├── 08_port_stats.png
    ├── 09_iperf.png
    ├── 10_ping_under_load.png
    ├── 11_wireshark_icmp.png
    ├── 12_wireshark_openflow.png
    └── 13_rtt_analysis.png
```

---

## Proof of Execution

### 01 – Ryu controller running, switch connected
![Controller running](screenshots/01_controller_running.png)

### 02 – Topology started, mininet> prompt visible
![Topology start](screenshots/02_topology_start.png)

### 03 – pingall showing 0% packet loss
![pingall](screenshots/03_pingall.png)

### 04 – Scenario A: h1 → h2 ping (same switch, low RTT)
![Scenario A](screenshots/04_scenario_a_ping.png)

### 05 – Scenario B: h1 → h3 ping (cross-switch, high RTT)
![Scenario B](screenshots/05_scenario_b_ping.png)

### 06 – 100-ping delay variation test (h1 → h3)
![Delay variation](screenshots/06_delay_variation.png)
![Delay variation](screenshots/06_delay_variation2.png)

### 07 – Flow table dumps (s1, s2, s3 after ping tests)
![Flow tables](screenshots/07_flow_tables.png)

### 08 – Port statistics (ovs-ofctl dump-ports s1)
![Port stats](screenshots/08_port_stats.png)

### 09 – iperf3 throughput test (h1 → h3)
![iperf](screenshots/09_iperf.png)

### 10 – Ping under iperf load (delay variation under traffic)
![Ping under load](screenshots/10_ping_under_load.png)

### 11 – Wireshark: ICMP echo request/reply capture
![Wireshark ICMP](screenshots/11_wireshark_icmp.png)

### 12 – RTT analysis output (analyze_rtt.py)
![RTT analysis](screenshots/12_rtt_analysis.png)

---

## References

1. Mininet Overview – https://mininet.org/overview/
2. Mininet Walkthrough – https://mininet.org/walkthrough/
3. Ryu SDN Framework Documentation – https://ryu.readthedocs.io/en/latest/
4. OpenFlow 1.3 Specification – https://opennetworking.org/wp-content/uploads/2014/10/openflow-spec-v1.3.0.pdf
5. Open vSwitch Documentation – https://docs.openvswitch.org/en/latest/
6. Mininet GitHub – https://github.com/mininet/mininet
7. Ryu OpenFlow Controller Examples – https://github.com/osrg/ryu/tree/master/ryu/app