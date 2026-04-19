# 🛡️ NEXUS: Autonomous RFID Logistics Ecosystem
> **A Cyber-Physical System (CPS) leveraging Reinforcement Learning for Warehouse Optimization.**

![Python](https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![Flask](https://img.shields.io/badge/flask-%23000.svg?style=for-the-badge&logo=flask&logoColor=white)
![AI](https://img.shields.io/badge/Reinforcement%20Learning-DQN-green?style=for-the-badge)
![IoT](https://img.shields.io/badge/IoT-RFID%20Integration-blue?style=for-the-badge)

---

## 📺 System Overview
NEXUS is not just a tracking tool; it is a **Digital Twin** that learns. By integrating physical IoT sensors with a Deep Q-Network (DQN), the system autonomously predicts restocking needs and minimizes supply chain friction.



### 🌌 The Architecture
The system operates on a four-layer architecture to ensure seamless communication between the hardware and the AI brain:

* **⚡ Physical Layer:** RFID scanning hardware (IoT device).
* **🌐 Network Layer:** Flask REST API for real-time telemetry ingestion.
* **🧠 Intelligence Layer:** Stable Baselines3 (DQN Agent) interacting with a Gymnasium environment.
* **📊 Visualization Layer:** A dynamic web dashboard with live data streaming and audit logs.



---

## 🚀 Technical Features
- **Real-time Synchronization:** Sub-second updates from IoT hardware to the web UI.
- **DQN Optimization:** A trained neural network that manages stock levels based on a custom reward function.
- **Data Sanitization:** Robust handling of byte-to-numeric casting for high-frequency data streams.
- **Auditability:** Complete logging system for every manual and autonomous action.

---

## 🛠️ Installation & Usage

### 1. Setup Environment
```bash
pip install flask gymnasium stable-baselines3 shimmy numpy
