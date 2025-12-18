#!/bin/bash
# scripts/mn_down.sh

echo "Cleaning Mininet..."
mn -c
rm -f /tmp/h_player.pid /tmp/h_attacker.pid /tmp/h_server.pid
echo "Clean complete."
