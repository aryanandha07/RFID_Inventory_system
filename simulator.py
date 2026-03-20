import requests
import time

def start_sim():
    print("--- VIRTUAL RFID SCANNER ---")
    print("Available Tags: TAG001, TAG002")
    print("Type a Tag ID to scan it OUT. Type 'EXIT' to quit.")
    
    while True:
        tag = input("\nScan Tag > ").strip().upper()
        if tag == 'EXIT': break
        if not tag: continue
        
        try:
            # This triggers the scan route in app.py
            requests.get(f"http://127.0.0.1:5000/scan/{tag}/OUT")
            print(f"DONE: {tag} removed from Digital Twin.")
        except:
            print("ERROR: Is app.py running?")

if __name__ == "__main__":
    start_sim()