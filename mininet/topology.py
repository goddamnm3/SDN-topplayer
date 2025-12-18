#!/usr/bin/python3

from mininet.topo import Topo
from mininet.net import Mininet
from mininet.node import RemoteController, OVSKernelSwitch
from mininet.link import TCLink
from mininet.log import setLogLevel, info
from mininet.cli import CLI
import os
import time

class EsportsTopo(Topo):
    def build(self):
        # Create Hosts
        h_player = self.addHost('h_player', ip='10.0.0.1', mac='00:00:00:00:00:01')
        h_attacker = self.addHost('h_attacker', ip='10.0.0.2', mac='00:00:00:00:00:02')
        h_server = self.addHost('h_server', ip='10.0.0.3', mac='00:00:00:00:00:03')

        # Create Switches
        s1 = self.addSwitch('s1', dpid='0000000000000001')
        s2 = self.addSwitch('s2', dpid='0000000000000002')
        s3 = self.addSwitch('s3', dpid='0000000000000003')

        # Create Links
        # Path A: h_player -> s2 -> s1 -> h_server (High Bandwidth, Low Delay)
        # Path B: h_player -> s2 -> s3 -> s1 -> h_server (Low Bandwidth, High Delay - Congestion Path)
        
        # Hosts to Access Switch (s2)
        self.addLink(h_player, s2, bw=100, delay='1ms')
        self.addLink(h_attacker, s2, bw=100, delay='1ms')
        
        # Server to Core Switch (s1)
        self.addLink(h_server, s1, bw=100, delay='1ms')

        # Inter-switch Links
        # Path A: s2 -> s1 (Direct)
        # This is the primary path, but we can make it susceptible to congestion
        self.addLink(s2, s1, port1=2, port2=2, bw=10, delay='2ms', max_queue_size=100) 

        # Path B: s2 -> s3 -> s1 (Alternative)
        # s2 -> s3
        self.addLink(s2, s3, port1=3, port2=1, bw=5, delay='10ms')
        # s3 -> s1
        self.addLink(s3, s1, port1=2, port2=3, bw=5, delay='10ms')

def run():
    topo = EsportsTopo()
    net = Mininet(topo=topo, controller=RemoteController, switch=OVSKernelSwitch, link=TCLink)
    
    info('*** Starting network\n')
    net.start()

    # Write PIDs to file for external scripts
    info('*** Writing Host PIDs to /tmp/\n')
    for host in net.hosts:
        with open(f'/tmp/{host.name}.pid', 'w') as f:
            f.write(str(host.pid))

    # Disable IPv6 to reduce noise
    for h in net.hosts:
        h.cmd("sysctl -w net.ipv6.conf.all.disable_ipv6=1")
        h.cmd("sysctl -w net.ipv6.conf.default.disable_ipv6=1")
        h.cmd("sysctl -w net.ipv6.conf.lo.disable_ipv6=1")

    info('*** Running CLI\n')
    CLI(net)

    info('*** Stopping network\n')
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    run()
