DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS logs;

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rfid_tag TEXT UNIQUE NOT NULL,
    item_name TEXT NOT NULL,
    stock_count INTEGER DEFAULT 0,
    threshold INTEGER DEFAULT 5  -- If stock falls below this, the Digital Twin turns RED
);

CREATE TABLE logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rfid_tag TEXT NOT NULL,
    action TEXT NOT NULL, -- 'IN' or 'OUT'
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);