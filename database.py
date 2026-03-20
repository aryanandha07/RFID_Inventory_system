import sqlite3

def init_db():
    connection = sqlite3.connect('inventory.db')
    
    with open('schema.sql') as f:
        connection.executescript(f.read())

    cur = connection.cursor()

    
    cur.execute("INSERT INTO products (rfid_tag, item_name, stock_count) VALUES (?, ?, ?)",
                ('TAG001', 'Arduino Uno', 10))
    cur.execute("INSERT INTO products (rfid_tag, item_name, stock_count) VALUES (?, ?, ?)",
                ('TAG002', 'RFID Reader', 5))

    connection.commit()
    connection.close()
    print("Database initialized successfully!")

if __name__ == "__main__":
    init_db()