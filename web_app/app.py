from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_socketio import SocketIO
from config import Config
import subprocess
import os
import threading
import time
import requests
import json
import random

app = Flask(__name__)
app.config.from_object(Config)
socketio = SocketIO(app, async_mode='eventlet')

# --- Helper Functions ---

def run_script(script_name, *args):
    script_path = os.path.join(app.config['SCRIPTS_DIR'], script_name)
    cmd = [script_path] + list(args)
    try:
        subprocess.Popen(cmd)
        return True, "Script started"
    except Exception as e:
        return False, str(e)

def parse_iperf_udp(log_file):
    """
    Parses UDP iperf3 logs for Jitter, Loss, and Throughput.
    """
    path = os.path.join(app.config['LOGS_DIR'], log_file)
    if not os.path.exists(path):
        return None
    
    try:
        with open(path, 'r') as f:
            # Read last 10 lines to find a valid interval line
            lines = f.readlines()[-10:]
        
        for line in reversed(lines):
            # Look for lines with 'sec', 'Mbits/sec' (or Kbits), 'ms', and '%'
            if "sec" in line and "ms" in line and "%" in line:
                parts = line.split()
                try:
                    # Example: [  5] 4.00-5.00 sec  128 KBytes  1.05 Mbits/sec  0.123 ms  0/95 (0%)
                    # Find jitter (ms)
                    if 'ms' in parts:
                        ms_idx = parts.index('ms')
                        jitter = float(parts[ms_idx-1])
                    else:
                        jitter = 0.0

                    # Find loss %
                    # Look for the part containing '%'
                    loss_part = next((p for p in parts if '%' in p), "0%")
                    loss_pct = float(loss_part.strip('()%'))
                    
                    # Find throughput
                    # Usually before 'Mbits/sec' or 'Kbits/sec'
                    if 'Mbits/sec' in parts:
                        bw_idx = parts.index('Mbits/sec')
                        throughput = float(parts[bw_idx-1])
                    elif 'Kbits/sec' in parts:
                        bw_idx = parts.index('Kbits/sec')
                        throughput = float(parts[bw_idx-1]) / 1000.0
                    else:
                        throughput = 0.0

                    return {'jitter': jitter, 'loss': loss_pct, 'throughput': throughput}
                except ValueError:
                    continue
    except Exception:
        pass
    return None

def parse_iperf_tcp(log_file):
    """
    Parses TCP iperf3 logs for Throughput.
    """
    path = os.path.join(app.config['LOGS_DIR'], log_file)
    if not os.path.exists(path):
        return None
    
    try:
        with open(path, 'r') as f:
            lines = f.readlines()[-10:]
        
        for line in reversed(lines):
            # Example: [  5] 1.00-2.00 sec  1.25 MBytes  10.5 Mbits/sec
            if "sec" in line and ("Mbits/sec" in line or "Kbits/sec" in line):
                parts = line.split()
                try:
                    if 'Mbits/sec' in parts:
                        bw_idx = parts.index('Mbits/sec')
                        throughput = float(parts[bw_idx-1])
                    elif 'Kbits/sec' in parts:
                        bw_idx = parts.index('Kbits/sec')
                        throughput = float(parts[bw_idx-1]) / 1000.0
                    else:
                        throughput = 0.0
                    
                    return {'throughput': throughput}
                except ValueError:
                    continue
    except Exception:
        pass
    return None

def background_monitor():
    """
    Periodically fetch stats from Ryu and parse logs, then push to clients.
    """
    while True:
        time.sleep(app.config['POLL_INTERVAL'])
        
        # 1. Fetch Link Stats from Ryu
        link_metrics = {}
        try:
            resp = requests.get(f"{app.config['RYU_API_URL']}/qos/stats/links", timeout=0.5)
            if resp.status_code == 200:
                link_metrics = resp.json()
                socketio.emit('link_metrics', link_metrics)
        except:
            pass # Ryu might be down
            
        # 2. Calculate Player Metrics (UDP)
        udp_data = parse_iperf_udp('game_player.log')
        
        fps = 60
        rtt = 20
        loss = 0
        jitter = 0
        throughput = 0
        
        if udp_data:
            jitter = udp_data['jitter']
            loss = udp_data['loss']
            throughput = udp_data['throughput']
            
            # Estimate RTT based on Jitter (heuristic) + Base RTT
            rtt = 20 + (jitter * 2) 
            
            # Estimate FPS
            fps = 60 - (loss * 2) - (jitter / 5)
            if fps < 10: fps = 10
            if fps > 60: fps = 60
        else:
            fps = 0
            rtt = 0
        
        player_data = {
            'fps_est': round(fps, 1),
            'rtt_ms': round(rtt, 2),
            'loss_pct': round(loss, 2),
            'jitter_ms': round(jitter, 3),
            'throughput_mbps': round(throughput, 2)
        }
        socketio.emit('player_metrics', player_data)

        # 3. Calculate Attacker Metrics (TCP)
        tcp_data = parse_iperf_tcp('attack_attacker.log')
        attack_throughput = 0
        if tcp_data:
            attack_throughput = tcp_data['throughput']
            
        attacker_data = {
            'throughput_mbps': round(attack_throughput, 2)
        }
        socketio.emit('attacker_metrics', attacker_data)

# Start background thread
bg_thread = threading.Thread(target=background_monitor)
bg_thread.daemon = True
bg_thread.start()

# --- Routes ---

@app.route('/')
def index():
    if 'user' in session:
        return redirect(url_for(session['role']))
    return render_template('index.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']
    
    if username in app.config['USERS'] and app.config['USERS'][username] == password:
        session['user'] = username
        session['role'] = username # simple role mapping
        return redirect(url_for(username))
    
    return render_template('index.html', error="Invalid credentials")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/player')
def player():
    # Allow access if logged in as ANY user
    if 'user' not in session: return redirect(url_for('index'))
    return render_template('player.html')

@app.route('/attacker')
def attacker():
    # Allow access if logged in as ANY user
    if 'user' not in session: return redirect(url_for('index'))
    return render_template('attacker.html')

@app.route('/admin')
def admin():
    # Allow access if logged in as ANY user
    if 'user' not in session: return redirect(url_for('index'))
    return render_template('admin.html')

# --- API ---

@app.route('/api/game/<action>', methods=['POST'])
def api_game(action):
    if action not in ['start', 'stop']: return jsonify({'error': 'Invalid action'}), 400
    
    script_action = 'start_game' if action == 'start' else 'stop_game'
    success, msg = run_script('traffic.sh', script_action)
    return jsonify({'message': msg, 'success': success})

@app.route('/api/attack/<action>', methods=['POST'])
def api_attack(action):
    if action not in ['start', 'stop']: return jsonify({'error': 'Invalid action'}), 400
    
    script_action = 'start_attack' if action == 'start' else 'stop_attack'
    success, msg = run_script('traffic.sh', script_action)
    return jsonify({'message': msg, 'success': success})

@app.route('/api/policy', methods=['GET', 'POST'])
def api_policy():
    if request.method == 'POST':
        data = request.json
        try:
            resp = requests.post(f"{app.config['RYU_API_URL']}/qos/policy", json=data)
            return jsonify(resp.json())
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    else:
        try:
            resp = requests.get(f"{app.config['RYU_API_URL']}/qos/policy")
            return jsonify(resp.json())
        except Exception as e:
            return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000)
