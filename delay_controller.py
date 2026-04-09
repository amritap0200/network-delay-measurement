#!/usr/bin/env python3
"""
Network Delay Measurement Tool - Ryu Controller
Problem 15: SDN controller with learning switch + delay logging
Author: Aniyath Amrita Pradeep | PES2UG24CS919

Implements:
  - OpenFlow 1.3 packet_in handler
  - MAC learning table per switch
  - Explicit flow rule installation (match on eth_dst, action: output port)
  - Packet count logging for flow monitoring
  - ARP flooding logic
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ether_types, arp, ipv4, icmp
import datetime
import csv
import os


LOG_FILE = "flow_events.csv"


class DelayMeasurementController(app_manager.RyuApp):
    """Learning switch controller with delay-aware logging."""

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # mac_to_port[dpid][mac] = port
        self.mac_to_port = {}
        self.packet_in_count = {}   # count packet_in events per switch
        self._init_log()

    def _init_log(self):
        """Initialize CSV log file with headers."""
        with open(LOG_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'timestamp', 'dpid', 'in_port',
                'eth_src', 'eth_dst', 'action', 'out_port'
            ])
        self.logger.info("Flow event log initialized: %s", LOG_FILE)

    def _log_event(self, dpid, in_port, eth_src, eth_dst, action, out_port):
        """Append a flow event to the CSV log."""
        with open(LOG_FILE, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.datetime.now().isoformat(),
                hex(dpid), in_port, eth_src, eth_dst, action, out_port
            ])

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """
        On switch connection: install a table-miss flow entry.
        Table-miss: match=* (any), action=send to controller (packet_in).
        This ensures unknown packets are always forwarded to the controller.
        """
        datapath = ev.msg.datapath
        ofproto  = datapath.ofproto
        parser   = datapath.ofproto_parser
        dpid     = datapath.id

        self.logger.info("Switch connected: dpid=%s", hex(dpid))
        self.mac_to_port.setdefault(dpid, {})
        self.packet_in_count[dpid] = 0

        # Install table-miss entry: lowest priority, send to controller
        match  = parser.OFPMatch()
        actions = [parser.OFPActionOutput(
            ofproto.OFPP_CONTROLLER,
            ofproto.OFPCML_NO_BUFFER
        )]
        self._add_flow(datapath, priority=0, match=match, actions=actions)
        self.logger.info("Table-miss flow installed on dpid=%s", hex(dpid))

    def _add_flow(self, datapath, priority, match, actions,
                  idle_timeout=30, hard_timeout=120):
        """
        Helper: install a flow rule on a switch.
        Match-action: if packet matches 'match', apply 'actions'.
        idle_timeout=30: rule removed after 30s of inactivity.
        hard_timeout=120: rule always removed after 120s.
        """
        ofproto = datapath.ofproto
        parser  = datapath.ofproto_parser

        inst = [parser.OFPInstructionActions(
            ofproto.OFPIT_APPLY_ACTIONS, actions
        )]
        mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=inst,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout
        )
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        """
        Core handler: called when a packet has no matching flow rule.
        Logic:
          1. Learn source MAC -> in_port mapping.
          2. If destination MAC is known: install flow rule + forward.
          3. If destination MAC is unknown: flood to all ports.
        """
        msg      = ev.msg
        datapath = msg.datapath
        ofproto  = datapath.ofproto
        parser   = datapath.ofproto_parser
        dpid     = datapath.id
        in_port  = msg.match['in_port']

        # Parse Ethernet header
        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]

        # Ignore LLDP (link discovery overhead)
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        eth_dst = eth.dst
        eth_src = eth.src

        # Update packet_in counter
        self.packet_in_count[dpid] = self.packet_in_count.get(dpid, 0) + 1

        # Learn: record that eth_src is reachable via in_port on this switch
        self.mac_to_port[dpid][eth_src] = in_port
        self.logger.info(
            "PKT_IN dpid=%s in_port=%s src=%s dst=%s (total_pkt_in=%d)",
            hex(dpid), in_port, eth_src, eth_dst, self.packet_in_count[dpid]
        )

        # Decide output port
        if eth_dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][eth_dst]
            action_label = "FORWARD"

            # Install a proactive flow rule so future packets bypass controller
            actions = [parser.OFPActionOutput(out_port)]
            match   = parser.OFPMatch(in_port=in_port, eth_dst=eth_dst)
            self._add_flow(datapath, priority=10, match=match, actions=actions)
            self.logger.info(
                "Flow installed: dpid=%s match=(in_port=%s,eth_dst=%s) "
                "action=output:%s priority=10",
                hex(dpid), in_port, eth_dst, out_port
            )
        else:
            # Unknown destination: flood
            out_port = ofproto.OFPP_FLOOD
            action_label = "FLOOD"

        # Log the event
        self._log_event(dpid, in_port, eth_src, eth_dst,
                        action_label, out_port)

        # Send the current packet out
        actions  = [parser.OFPActionOutput(out_port)]
        data     = msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        out      = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data
        )
        datapath.send_msg(out)

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        """Log flow stats when requested (for documentation/screenshots)."""
        body = ev.msg.body
        self.logger.info("===== FLOW TABLE (dpid=%s) =====", hex(ev.msg.datapath.id))
        self.logger.info("%-10s %-10s %-20s %-20s %-10s %-10s",
                         'Priority', 'In-Port', 'Eth-Dst', 'Actions',
                         'Packets', 'Bytes')
        for stat in sorted(body, key=lambda s: s.priority, reverse=True):
            self.logger.info(
                "%-10s %-10s %-20s %-20s %-10d %-10d",
                stat.priority,
                stat.match.get('in_port', '*'),
                stat.match.get('eth_dst', '*'),
                str(stat.instructions),
                stat.packet_count,
                stat.byte_count
            )
