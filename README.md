
🛡️ NEXUS: Intelligent RFID & Autonomous Logistics
A First-Year B.Tech Project by Aryanandha

NEXUS is an advanced Cyber-Physical Production System (CPPS) that transforms traditional inventory tracking into a self-optimizing "Smart Warehouse." By integrating IoT telemetry with Deep Reinforcement Learning, the system creates a functional Digital Twin that learns optimal logistics strategies.

🌟 Project Highlights
IoT Backbone: Real-time data acquisition using RFID hardware via a RESTful API.

AI Core: Powered by a Deep Q-Network (DQN) agent that analyzes stock velocity and automates restocking decisions.

Web Dashboard: A professional, responsive UI for real-time monitoring of global inventory and system logs.

Data Integrity: Custom sanitization layers to handle binary-to-numeric casting from high-frequency IoT streams.

🏗️ System Layers
Physical (IoT): RFID hardware scans and tag data ingestion.

Data (Digital Twin): SQLite database acting as the environment's memory.

Intelligence (AI): Stable Baselines3 (DQN) model trained over 10,000 timesteps.

Application (Web): Flask-based command center for human oversight.

🚀 Getting Started
Installation
Bash
pip install flask gymnasium stable-baselines3 shimmy numpy
Running the System
Initialize DB: python reset_db.py

Start Server: python app.py

View Dashboard: Navigate to http://localhost:5000

📊 Technical Presentation Points
Reward Function: The AI is penalized for stock-outs and rewarded for maintaining efficient carrying levels.

Asynchronous Processing: The IoT hardware and the AI model interact seamlessly through the shared SQL state.

DevOps: Version control managed via Git/GitHub with a focus on reproducibility.
