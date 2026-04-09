#!/usr/bin/env python3
"""
Network Delay Measurement Tool - Custom Topology
Problem 15: Measure and analyze latency between hosts
Author: Aniyath Amrita Pradeep | PES2UG24CS919
"""

from mininet.net import Mininet
from mininet.node import Controller, RemoteController, OVSKernelSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.link import TCLink


def create_topology():
    """
    Topology:
        h1 --- s1 --- s2 --- s3 --- h3
        h2 ---/           \--- h4
        s1 directly connected to s3 (longer path, higher delay)
    
    Link delays:
        host-switch: 1ms
        s1-s2: 5ms
        s2-s3: 10ms
        s1-s3: 20ms (direct but "longer" logical path for comparison)
    """
    net = Mininet(
        controller=RemoteController,
        switch=OVSKernelSwitch,
        link=TCLink,
        autoSetMacs=True
    )

    info("*** Adding Ryu remote controller\n")
    c0 = net.addController('c0', controller=RemoteController,
                            ip='127.0.0.1', port=6633)

    info("*** Adding switches\n")
    s1 = net.addSwitch('s1', protocols='OpenFlow13')
    s2 = net.addSwitch('s2', protocols='OpenFlow13')
    s3 = net.addSwitch('s3', protocols='OpenFlow13')

    info("*** Adding hosts\n")
    h1 = net.addHost('h1', ip='10.0.0.1/24')
    h2 = net.addHost('h2', ip='10.0.0.2/24')
    h3 = net.addHost('h3', ip='10.0.0.3/24')
    h4 = net.addHost('h4', ip='10.0.0.4/24')

    info("*** Creating links with delays\n")
    # Host to switch links (1ms each)
    net.addLink(h1, s1, cls=TCLink, delay='1ms', bw=100)
    net.addLink(h2, s1, cls=TCLink, delay='1ms', bw=100)
    net.addLink(h3, s3, cls=TCLink, delay='1ms', bw=100)
    net.addLink(h4, s3, cls=TCLink, delay='1ms', bw=100)

    # Switch to switch links (different delays = different paths)
    net.addLink(s1, s2, cls=TCLink, delay='5ms',  bw=100)  # short path
    net.addLink(s2, s3, cls=TCLink, delay='10ms', bw=100)  # short path continues
    net.addLink(s1, s3, cls=TCLink, delay='20ms', bw=100)  # direct but "long" path

    info("*** Starting network\n")
    net.start()

    info("*** Setting OpenFlow13 on all switches\n")
    for sw in [s1, s2, s3]:
        sw.cmd(f'ovs-vsctl set bridge {sw.name} protocols=OpenFlow13')

    info("\n*** Topology ready. Hosts: h1=10.0.0.1, h2=10.0.0.2, "
         "h3=10.0.0.3, h4=10.0.0.4\n")
    info("*** Run test scenarios from a separate terminal, or use CLI\n\n")

    CLI(net)

    info("*** Stopping network\n")
    net.stop()


if __name__ == '__main__':
    setLogLevel('info')
    create_topology()
