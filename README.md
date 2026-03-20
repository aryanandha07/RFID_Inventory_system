# RFID NEXUS | Cyber-Physical Inventory Digital Twin

**Project Overview**
This project is a high-fidelity Digital Twin for warehouse management. It creates a seamless loop between physical item movement and a digital inventory dashboard. Using RFID technology (simulated) and a Flask-based backend, the system provides real-time visibility and AI-driven stock forecasting.

## 🚀 Key Features
* **Digital Twin Visualization:** A real-time grid view of the warehouse shelves that changes color based on stock health.
* **Predictive AI Analytics:** Automatically calculates "Days to Depletion" based on item consumption velocity.
* **Event Logging:** Full audit trail of every 'IN' and 'OUT' scan with timestamps.
* **Hardware-Agnostic Design:** Can interface with physical Arduino/MFRC522 hardware or the included Software Simulator.

## 🛠️ Tech Stack
* **Backend:** Python 3.x, Flask
* **Database:** SQLite3
* **Frontend:** HTML5, CSS3 (Modern UI), Chart.js
* **Communication:** RESTful API & Serial Communication

## 📦 Installation & Setup

1. **Clone the Project:**
   ```bash
   git clone [https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git](https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git)
   cd YOUR_REPO_NAME
   🎮 Running the Simulation


To see the Digital Twin in action without physical hardware:

Start the Server:
Run python app.py in your first terminal.

Start the Simulator:
Run python simulator.py in your second terminal.

View Dashboard:
Open http://127.0.0.1:5000 in your browser.

Simulate a Scan:
Type TAG001 in the simulator terminal to see the Digital Twin update instantly.
