#!/bin/bash
# scripts/mn_up.sh

# Ensure root
if [ "$EUID" -ne 0 ]; then
  echo "Please run as root"
  exit
fi

# Clean first
./scripts/mn_down.sh

echo "Starting Mininet Topology..."
python3 mininet/topology.py
