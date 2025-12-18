# 基于 SDN 的电竞宿舍网络质量保障系统 (SDN E-sports QoS)

本项目是一个基于 SDN (Software Defined Networking) 的网络实验演示系统，模拟大学宿舍网络环境。在网络拥塞（如下载大文件）时，通过 SDN 控制器动态调整路由策略，优先保障游戏流量（UDP）的低延迟和低丢包。

---

## 🛠️ 环境要求

本项目设计运行于 **Ubuntu 20.04 LTS** 或 **Ubuntu 22.04 LTS** 虚拟机中。

### 核心依赖
*   **Python**: 3.8+
*   **Mininet**: 2.3.0+
*   **Open vSwitch (OVS)**: 2.13+
*   **Ryu Controller**: 4.34+
*   **iperf3**: 用于流量生成

---

## 🚀 从零部署指南

### 1. 安装系统依赖
打开终端，执行以下命令安装必要的系统工具：

```bash
sudo apt-get update
sudo apt-get install -y mininet openvswitch-switch python3-pip iperf3 git net-tools
```

### 2. 获取代码
将本项目代码拷贝到虚拟机中，例如放在 `~/sdn-esports-qos`。

### 3. 安装 Python 依赖
进入项目目录并安装 Python 库：

```bash
cd sdn-esports-qos
sudo pip3 install -r requirements.txt
```
*(注意：建议使用 `sudo` 安装以确保 Mininet 脚本能全局调用库，或者使用 venv 但需确保 sudo 执行时能找到环境)*

### 4. 赋予脚本执行权限
```bash
chmod +x scripts/*.sh
```

---

## ▶️ 启动与运行

### 一键启动
使用 root 权限运行启动脚本：

```bash
sudo ./scripts/run_all.sh
```

脚本将自动执行以下操作：
1.  清理旧的 Mininet/OVS 环境 (`mn -c`)。
2.  启动 **Ryu 控制器** (监听 6633 和 8080 端口)。
3.  启动 **Mininet 拓扑** (创建主机 h_player, h_attacker, h_server 和交换机 s1-s3)。
4.  启动 **Web 后端** (监听 5000 端口)。

### 访问控制台
启动成功后，打开虚拟机内的浏览器（如 Firefox），访问以下地址：

*   **玩家面板 (Player)**: [http://localhost:5000/player](http://localhost:5000/player)
    *   *账号/密码*: `player` / `player`
*   **干扰者面板 (Attacker)**: [http://localhost:5000/attacker](http://localhost:5000/attacker)
    *   *账号/密码*: `attacker` / `attacker`
*   **管理员面板 (Admin)**: [http://localhost:5000/admin](http://localhost:5000/admin)
    *   *账号/密码*: `admin` / `admin`

---

## 🧪 演示流程 (Checklist)

请按照以下顺序进行演示，以展示最佳效果：

### 1. 基准测试 (无干扰)
*   [ ] **Player 页面**: 点击 **"Start Game"**。
*   [ ] **观察**: FPS 稳定在 **60** 左右，RTT 约 **20ms**，丢包率 **0%**。
*   [ ] **Admin 页面**: 查看拓扑图，流量应主要流经上方路径 (Path A, s2-s1)，链路显示绿色。

### 2. 引入干扰 (模拟拥塞)
*   [ ] **Attacker 页面**: 点击 **"Start Download"**。
*   [ ] **Player 页面**: 观察指标**剧烈恶化**。
    *   FPS 跌至 **10-30**。
    *   RTT 飙升 (>100ms)。
    *   丢包率增加。
*   [ ] **Admin 页面**: s2-s1 链路变红，显示高带宽占用。

### 3. SDN 动态优化 (QoS 生效)
*   [ ] **Admin 页面**: 点击 **"Player High Priority"** 策略按钮。
*   [ ] **Player 页面**: 观察指标**迅速恢复**。
    *   FPS 回升至 **55-60**。
    *   RTT 降低。
*   [ ] **Admin 页面**: 观察拓扑，干扰流量 (Attacker) 可能被重路由至下方路径 (Path B, s2-s3-s1)，或者在 s2 端口被限速/降级（取决于具体流表实现）。

### 4. 反向测试 (可选)
*   [ ] **Admin 页面**: 点击 **"Attacker High Priority"**。
*   [ ] **Player 页面**: 指标再次恶化，证明策略切换有效。

---

## 🛑 停止与清理

实验结束后，务必运行停止脚本以释放资源：

```bash
sudo ./scripts/stop_all.sh
```

---

## ❓ 常见问题排错 (Troubleshooting)

**Q1: 启动时提示 "Address already in use"？**
*   **原因**: 上次运行未正常关闭，端口 (6633, 8080, 5000) 被占用。
*   **解决**: 运行 `sudo ./scripts/stop_all.sh`。如果仍不行，手动 kill 进程：`sudo killall ryu-manager python3`。

**Q2: Mininet 报错 "Exception: Could not find a default controller"？**
*   **原因**: Ryu 控制器未启动或启动慢。
*   **解决**: `run_all.sh` 中已有 `sleep 5` 等待 Ryu 就绪。如果虚拟机较慢，可尝试增加 sleep 时间。

**Q3: Web 页面图表不显示数据？**
*   **原因**: WebSocket 连接失败或 Ryu API 不通。
*   **解决**:
    1.  按 F12 查看浏览器控制台是否有 JS 错误。
    2.  检查 `logs/web.log` 是否有报错。
    3.  检查 `logs/ryu.log` 确认 Ryu 是否正常运行且发现了链路。

**Q4: 流量脚本不起作用 (Start Game 无反应)？**
*   **原因**: `iperf3` 未安装，或 PID 文件丢失。
*   **解决**: 确认 `sudo apt install iperf3` 已执行。检查 `/tmp/h_player.pid` 是否存在。

**Q5: 权限错误？**
*   **解决**: 必须使用 `sudo` 运行脚本，因为 Mininet 和 OVS 需要 root 权限操作网络栈。

---

## 📂 目录结构说明

```text
sdn-esports-qos/
├── mininet/topology.py      # Mininet 拓扑定义 (Python)
├── ryu_app/esports_qos_app.py # Ryu 控制器逻辑 (QoS, API)
├── web_app/                 # Web 前后端
│   ├── app.py               # Flask 后端
│   ├── templates/           # HTML 页面
│   └── static/              # CSS/JS
├── scripts/                 # 自动化脚本
│   ├── run_all.sh           # 一键启动
│   ├── stop_all.sh          # 一键停止
│   └── traffic.sh           # 流量控制底层脚本
├── logs/                    # 运行日志
└── requirements.txt         # Python 依赖
```
