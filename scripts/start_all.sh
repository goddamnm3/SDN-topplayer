#!/bin/bash

# 确保脚本以 root 运行
if [ "$EUID" -ne 0 ]
  then echo "Please run as root"
  exit
fi

# 获取脚本所在目录的上一级目录作为项目根目录
PROJECT_ROOT=$(dirname $(dirname $(readlink -f $0)))
cd $PROJECT_ROOT

# 创建日志目录
mkdir -p logs

echo ">>> [1/4] Cleaning up previous environment..."
mn -c > /dev/null 2>&1
killall ryu-manager > /dev/null 2>&1
pkill -f "python3 web_app/app.py" > /dev/null 2>&1

echo ">>> [2/4] Starting Ryu Controller..."
# 启动 Ryu，加载自定义应用和内置的 rest_topology, ofctl_rest 用于 API
# --observe-links 用于自动发现链路
ryu-manager ryu_app/esports_qos_app.py \
    --observe-links \
    --ofp-tcp-listen-port 6633 \
    --wsapi-port 8080 \
    > logs/ryu.log 2>&1 &
RYU_PID=$!
echo "Ryu started with PID $RYU_PID. Logs in logs/ryu.log"

echo ">>> Waiting for Ryu to initialize..."
sleep 5

echo ">>> [3/4] Starting Mininet Topology..."
# 启动 Mininet，连接到远程控制器 (本地的 Ryu)
python3 mininet/topology.py > logs/mininet.log 2>&1 &
MN_PID=$!
echo "Mininet started with PID $MN_PID. Logs in logs/mininet.log"

echo ">>> [4/4] Starting Web Dashboard..."
# 启动 Flask Web App
export FLASK_APP=web_app/app.py
export FLASK_ENV=development
python3 web_app/app.py > logs/web.log 2>&1 &
WEB_PID=$!
echo "Web Server started with PID $WEB_PID. Logs in logs/web.log"

echo "=================================================="
echo "System is RUNNING!"
echo "Web Dashboard: http://localhost:5000"
echo "Use ./scripts/stop_all.sh to stop."
echo "=================================================="
