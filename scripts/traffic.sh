#!/bin/bash

# Usage: ./traffic.sh <action>
# Actions: start_game, stop_game, start_attack, stop_attack

ACTION=$1
LOG_DIR="../logs"
mkdir -p $LOG_DIR

# Helper function to run command in host namespace
run_in_host() {
    HOST=$1
    CMD=$2
    LOG_FILE=$3
    PID_FILE="/tmp/${HOST}.pid"
    
    if [ ! -f "$PID_FILE" ]; then
        echo "Error: PID file for $HOST not found. Is Mininet running?"
        exit 1
    fi
    
    PID=$(cat "$PID_FILE")
    # Use sh -c to handle redirection properly inside the namespace
    if [ -n "$LOG_FILE" ]; then
        mnexec -a $PID sh -c "$CMD > $LOG_FILE 2>&1" &
    else
        mnexec -a $PID $CMD &
    fi
}

kill_in_host() {
    HOST=$1
    PATTERN=$2
    PID_FILE="/tmp/${HOST}.pid"
    
    if [ ! -f "$PID_FILE" ]; then
        echo "Error: PID file for $HOST not found."
        return
    fi
    
    PID=$(cat "$PID_FILE")
    # Use nsenter to kill process inside the namespace
    # Or simply pkill -P <PID> if we knew the child PID, but pattern matching is easier globally 
    # if we are careful, but mnexec runs as root usually.
    # Safer: use mnexec to run pkill
    mnexec -a $PID pkill -f "$PATTERN"
}

case "$ACTION" in
    start_game)
        echo "Starting Game Traffic..."
        # Server: UDP Server on port 9999
        run_in_host h_server "iperf3 -s -p 9999 -1" "$LOG_DIR/game_server.log"
        sleep 1
        # Player: UDP Client, 1Mbps, 1000s (long enough)
        # -u: UDP, -b: Bandwidth, -t: Time, -l: Length (small packets ~100B for game sim)
        # --forceflush to ensure logs are written immediately
        run_in_host h_player "iperf3 -c 10.0.0.3 -p 9999 -u -b 1M -l 100 -t 1000 -i 1 --forceflush" "$LOG_DIR/game_player.log"
        echo "Game started: h_player -> h_server (UDP 9999)"
        ;;
        
    stop_game)
        echo "Stopping Game Traffic..."
        kill_in_host h_player "iperf3 -c 10.0.0.3 -p 9999"
        kill_in_host h_server "iperf3 -s -p 9999"
        ;;
        
    start_attack)
        echo "Starting Attack Traffic..."
        # Server: TCP Server on port 5001
        run_in_host h_server "iperf3 -s -p 5001 -1" "$LOG_DIR/attack_server.log"
        sleep 1
        # Attacker: TCP Client, Max Bandwidth
        run_in_host h_attacker "iperf3 -c 10.0.0.3 -p 5001 -t 1000 -i 1 --forceflush" "$LOG_DIR/attack_attacker.log"
        echo "Attack started: h_attacker -> h_server (TCP 5001)"
        ;;
        
    stop_attack)
        echo "Stopping Attack Traffic..."
        kill_in_host h_attacker "iperf3 -c 10.0.0.3 -p 5001"
        kill_in_host h_server "iperf3 -s -p 5001"
        ;;
        
    *)
        echo "Usage: $0 {start_game|stop_game|start_attack|stop_attack}"
        exit 1
        ;;
esac
