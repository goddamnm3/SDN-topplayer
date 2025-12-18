#!/bin/bash

# =================================================================
# SDN E-sports QoS System - One-Click Start Script
# =================================================================

# 1. Check for Root Privileges
if [ "$EUID" -ne 0 ]; then
  echo "❌  Error: This script must be run as root (sudo)."
  echo "    Usage: sudo ./scripts/run_all.sh"
  exit 1
fi

# 2. Setup Environment
# Get the project root directory (parent of 'scripts' dir)
PROJECT_ROOT=$(dirname $(dirname $(readlink -f $0)))
cd $PROJECT_ROOT

LOG_DIR="$PROJECT_ROOT/logs"
mkdir -p $LOG_DIR

echo "=================================================="
echo "🚀  Starting SDN E-sports QoS System"
echo "📂  Project Root: $PROJECT_ROOT"
echo "📝  Logs Directory: $LOG_DIR"
echo "=================================================="

# 3. Cleanup Previous Session
echo ">>> [1/4] Cleaning up previous environment..."
./scripts/stop_all.sh > /dev/null 2>&1
# Double check mininet cleanup
mn -c > /dev/null 2>&1

# 4. Start Ryu Controller
echo ">>> [2/4] Starting Ryu Controller..."
# We use PYTHONPATH to ensure ryu can find our app modules if needed, 
# though usually ryu-manager handles paths relative to CWD.
export PYTHONPATH=$PROJECT_ROOT
# Start Ryu in background
# --observe-links: Auto-discovery of topology
# --ofp-tcp-listen-port 6633: OpenFlow port
# --wsapi-port 8080: REST API port
ryu-manager ryu_app/esports_qos_app.py \
    --observe-links \
    --ofp-tcp-listen-port 6633 \
    --wsapi-port 8080 \
    > "$LOG_DIR/ryu.log" 2>&1 &
RYU_PID=$!
echo "    ✅ Ryu started (PID: $RYU_PID)"

# Wait for Ryu to initialize
echo "    ... Waiting 5s for Ryu to be ready ..."
sleep 5

# 5. Start Mininet Topology
echo ">>> [3/4] Starting Mininet Topology..."
# Mininet needs to connect to remote controller at 127.0.0.1:6633
python3 mininet/topology.py > "$LOG_DIR/mininet.log" 2>&1 &
MN_PID=$!
echo "    ✅ Mininet started (PID: $MN_PID)"

# Wait for Mininet to create hosts and switches
echo "    ... Waiting 5s for Mininet to initialize ..."
sleep 5

# 6. Start Web Dashboard
echo ">>> [4/4] Starting Web Dashboard..."
export FLASK_APP=web_app/app.py
export FLASK_ENV=development
# Using python3 directly. For production, use gunicorn:
# gunicorn --worker-class eventlet -w 1 -b 0.0.0.0:5000 web_app.app:app
python3 web_app/app.py > "$LOG_DIR/web.log" 2>&1 &
WEB_PID=$!
echo "    ✅ Web Server started (PID: $WEB_PID)"

# 7. Final Status
echo "=================================================="
echo "🎉  System is RUNNING!"
echo ""
echo "👉  Player Dashboard:   http://localhost:5000/player   (Login: player/player)"
echo "👉  Attacker Dashboard: http://localhost:5000/attacker (Login: attacker/attacker)"
echo "👉  Admin Dashboard:    http://localhost:5000/admin    (Login: admin/admin)"
echo ""
echo "📄  Logs are being written to $LOG_DIR/"
echo "    - Ryu:     tail -f logs/ryu.log"
echo "    - Mininet: tail -f logs/mininet.log"
echo "    - Web:     tail -f logs/web.log"
echo ""
echo "🛑  To stop the system, run: sudo ./scripts/stop_all.sh"
echo "=================================================="
