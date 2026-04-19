import sqlite3

conn = sqlite3.connect('inventory.db')
cursor = conn.cursor()

# Create tables if they don't exist
cursor.execute('''CREATE TABLE IF NOT EXISTS products 
                  (rfid_tag TEXT PRIMARY KEY, item_name TEXT, stock_count INTEGER, threshold INTEGER)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS logs 
                  (timestamp DATETIME DEFAULT CURRENT_TIMESTAMP, rfid_tag TEXT, action TEXT)''')

# Insert at least one item for the AI to "see"
cursor.execute("INSERT OR REPLACE INTO products VALUES ('TAG001', 'Demo Item', 25, 5)")

conn.commit()
conn.close()
print("Database initialized with Demo Item.")
