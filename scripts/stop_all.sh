#!/bin/bash

# =================================================================
# SDN E-sports QoS System - Cleanup Script
# =================================================================

if [ "$EUID" -ne 0 ]; then
  echo "Please run as root (sudo)"
  exit 1
fi

echo "🛑  Stopping SDN E-sports QoS System..."

# 1. Kill Web Server
echo ">>> Killing Web Server..."
pkill -f "python3 web_app/app.py"
pkill -f "gunicorn"

# 2. Kill Traffic Generators (iperf)
echo ">>> Killing Traffic Generators..."
killall iperf3 > /dev/null 2>&1
# Also clean up any mnexec processes
pkill -f "mnexec" > /dev/null 2>&1

# 3. Stop Mininet
echo ">>> Stopping Mininet..."
pkill -f "mininet/topology.py"
# Force cleanup Mininet (removes virtual interfaces, ovs bridges, etc.)
mn -c > /dev/null 2>&1

# 4. Stop Ryu
echo ">>> Stopping Ryu Controller..."
killall ryu-manager > /dev/null 2>&1

# 5. Remove PID files
rm -f /tmp/h_player.pid /tmp/h_attacker.pid /tmp/h_server.pid

echo "✅  Cleanup Complete. System stopped."
