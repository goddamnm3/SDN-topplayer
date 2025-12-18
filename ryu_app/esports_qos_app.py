from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, DEAD_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet
from ryu.lib.packet import ethernet, ipv4, tcp, udp, ether_types
from ryu.lib import hub
from ryu.app.wsgi import ControllerBase, WSGIApplication, route
from webob import Response
import json

# Constants
GAME_PORT = 9999
BULK_PORT = 5001
# s2 ports
PORT_TO_S1 = 2  # Path A (Direct)
PORT_TO_S3 = 3  # Path B (Via s3)

# REST API Instance Name
QOS_CONTROLLER_NAME = 'qos_controller'

class EsportsQoSApp(app_manager.RyuApp):
    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    _CONTEXTS = {'wsgi': WSGIApplication}

    def __init__(self, *args, **kwargs):
        super(EsportsQoSApp, self).__init__(*args, **kwargs)
        self.mac_to_port = {}
        self.datapaths = {}
        self.monitor_thread = hub.spawn(self._monitor)
        
        # Policy: 'balanced', 'player_high', 'attacker_high'
        self.policy = 'balanced' 
        
        # Stats storage
        self.port_stats = {} # {dpid: {port_no: (tx_bytes, rx_bytes, tx_dropped, rx_dropped, timestamp)}}
        self.link_usage = {} # {dpid: {port_no: {'bandwidth': bps, 'loss': rate}}}
        
        # Register REST API
        wsgi = kwargs['wsgi']
        wsgi.register(QoSController, {QOS_CONTROLLER_NAME: self})

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # Install table-miss flow entry
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self.add_flow(datapath, 0, match, actions)
        
        self.datapaths[datapath.id] = datapath

    def add_flow(self, datapath, priority, match, actions, buffer_id=None):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        inst = [parser.OFPInstructionActions(ofproto.OFPIT_APPLY_ACTIONS,
                                             actions)]
        if buffer_id:
            mod = parser.OFPFlowMod(datapath=datapath, buffer_id=buffer_id,
                                    priority=priority, match=match,
                                    instructions=inst)
        else:
            mod = parser.OFPFlowMod(datapath=datapath, priority=priority,
                                    match=match, instructions=inst)
        datapath.send_msg(mod)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def _packet_in_handler(self, ev):
        # If you hit this you might want to increase
        # the "miss_send_len" of your switch
        if ev.msg.msg_len < ev.msg.total_len:
            self.logger.debug("packet truncated: only %s of %s bytes",
                              ev.msg.msg_len, ev.msg.total_len)
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]

        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            # ignore lldp packet
            return
        
        dst = eth.dst
        src = eth.src
        dpid = datapath.id

        self.mac_to_port.setdefault(dpid, {})
        
        # Learn MAC
        self.mac_to_port[dpid][src] = in_port

        # Determine Output Port
        out_port = ofproto.OFPP_FLOOD
        
        # Check if we know the destination
        if dst in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst]
        
        # --- QoS Policy Logic for Switch s2 (dpid=2) ---
        # We only enforce policy at the access switch s2 where traffic enters
        if dpid == 2:
            # Check for IP packets
            ip_pkt = pkt.get_protocol(ipv4.ipv4)
            if ip_pkt:
                # Check for UDP (Game) or TCP (Bulk)
                udp_pkt = pkt.get_protocol(udp.udp)
                tcp_pkt = pkt.get_protocol(tcp.tcp)
                
                target_port = None
                
                # Identify Traffic Type
                is_game = False
                is_bulk = False
                
                if udp_pkt and (udp_pkt.dst_port == GAME_PORT or udp_pkt.src_port == GAME_PORT):
                    is_game = True
                elif tcp_pkt and (tcp_pkt.dst_port == BULK_PORT or tcp_pkt.src_port == BULK_PORT):
                    is_bulk = True
                
                # Apply Policy
                if is_game or is_bulk:
                    # Determine path based on policy
                    # Path A (Best): PORT_TO_S1
                    # Path B (Worst): PORT_TO_S3
                    
                    path_best = PORT_TO_S1
                    path_worst = PORT_TO_S3
                    
                    selected_out_port = None
                    
                    if self.policy == 'player_high':
                        if is_game: selected_out_port = path_best
                        if is_bulk: selected_out_port = path_worst
                    elif self.policy == 'attacker_high':
                        if is_game: selected_out_port = path_worst
                        if is_bulk: selected_out_port = path_best
                    else: # balanced
                        # Default to best path for both, or rely on L2 learning
                        # Here we force best path for simplicity unless we want load balancing
                        selected_out_port = path_best

                    # If the destination is NOT reachable via the uplinks (e.g. local delivery to h_player),
                    # we should NOT override out_port.
                    # We assume traffic TO server (h_server) goes via uplinks.
                    # h_server is on s1. So from s2, we must go via port 2 or 3.
                    # If dst is h_player (local on s2), out_port will be 1. We shouldn't change that.
                    
                    # Heuristic: If out_port is one of the uplinks (or unknown/flood), we can override.
                    # Or better: If dst is h_server (we can check MAC or IP if we knew it).
                    # For this demo, we assume traffic entering s2 from h_player/h_attacker destined to h_server needs routing.
                    
                    # Let's check if the learned out_port is actually one of the uplinks or if we are flooding
                    # If we are flooding, we might send to both, but we want to steer.
                    
                    # Simplified: If packet is destined to h_server (10.0.0.3), steer it.
                    if ip_pkt.dst == '10.0.0.3':
                        out_port = selected_out_port
        
        # Construct Action
        actions = [parser.OFPActionOutput(out_port)]

        # Install Flow
        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst, eth_src=src)
            # Verify if we have a valid buffer_id, if yes avoid sending data
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self.add_flow(datapath, 1, match, actions, msg.buffer_id)
                return
            else:
                self.add_flow(datapath, 1, match, actions)
        
        data = None
        if msg.buffer_id == ofproto.OFP_NO_BUFFER:
            data = msg.data

        out = parser.OFPPacketOut(datapath=datapath, buffer_id=msg.buffer_id,
                                  in_port=in_port, actions=actions, data=data)
        datapath.send_msg(out)

    def _monitor(self):
        while True:
            for dp in self.datapaths.values():
                self._request_stats(dp)
            hub.sleep(1)

    def _request_stats(self, datapath):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        req = parser.OFPPortStatsRequest(datapath, 0, ofproto.OFPP_ANY)
        datapath.send_msg(req)

    @set_ev_cls(ofp_event.EventOFPPortStatsReply, MAIN_DISPATCHER)
    def _port_stats_reply_handler(self, ev):
        body = ev.msg.body
        dpid = ev.msg.datapath.id
        
        self.port_stats.setdefault(dpid, {})
        self.link_usage.setdefault(dpid, {})
        
        current_time = time.time()
        
        for stat in body:
            port_no = stat.port_no
            # Skip LOCAL port
            if port_no == ofproto_v1_3.OFPP_LOCAL:
                continue
            
            # Previous stats
            prev = self.port_stats[dpid].get(port_no)
            
            if prev:
                tx_bytes_prev, rx_bytes_prev, tx_drop_prev, rx_drop_prev, time_prev = prev
                
                delta_time = current_time - time_prev
                if delta_time <= 0: continue
                
                # Calculate Throughput (Bits per second)
                tx_bps = (stat.tx_bytes - tx_bytes_prev) * 8 / delta_time
                rx_bps = (stat.rx_bytes - rx_bytes_prev) * 8 / delta_time
                
                # Calculate Drop Rate (Packets per second)
                tx_pps_drop = (stat.tx_dropped - tx_drop_prev) / delta_time
                rx_pps_drop = (stat.rx_dropped - rx_drop_prev) / delta_time
                
                self.link_usage[dpid][port_no] = {
                    'tx_bps': tx_bps,
                    'rx_bps': rx_bps,
                    'tx_dropped': stat.tx_dropped,
                    'rx_dropped': stat.rx_dropped,
                    'loss_rate': tx_pps_drop + rx_pps_drop
                }
            
            # Update stats
            self.port_stats[dpid][port_no] = (stat.tx_bytes, stat.rx_bytes, stat.tx_dropped, stat.rx_dropped, current_time)

import time

class QoSController(ControllerBase):
    def __init__(self, req, link, data, **config):
        super(QoSController, self).__init__(req, link, data, **config)
        self.app = data[QOS_CONTROLLER_NAME]

    @route('qos', '/policy', methods=['GET'])
    def get_policy(self, req, **kwargs):
        return Response(content_type='application/json', 
                        body=json.dumps({'mode': self.app.policy}))

    @route('qos', '/policy', methods=['POST'])
    def set_policy(self, req, **kwargs):
        try:
            body = json.loads(req.body)
            mode = body.get('mode')
            if mode in ['player_high', 'attacker_high', 'balanced']:
                self.app.policy = mode
                # Clear flows to enforce new policy immediately? 
                # For simplicity, we just let new flows match. 
                # In production, we should delete flows on s2.
                self._clear_flows(self.app.datapaths.get(2))
                return Response(status=200, body=json.dumps({'status': 'success', 'mode': mode}))
            else:
                return Response(status=400, body='Invalid mode')
        except Exception as e:
            return Response(status=500, body=str(e))

    @route('qos', '/stats/links', methods=['GET'])
    def get_link_stats(self, req, **kwargs):
        return Response(content_type='application/json',
                        body=json.dumps(self.app.link_usage))

    def _clear_flows(self, datapath):
        if not datapath: return
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        # Delete all flows except table-miss (priority 0)
        # We delete priority 1 flows
        match = parser.OFPMatch()
        mod = parser.OFPFlowMod(datapath=datapath, command=ofproto.OFPFC_DELETE,
                                out_port=ofproto.OFPP_ANY, out_group=ofproto.OFPG_ANY,
                                priority=1, match=match)
        datapath.send_msg(mod)
