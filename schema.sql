DROP TABLE IF EXISTS logs;
DROP TABLE IF EXISTS products;

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rfid_tag TEXT UNIQUE NOT NULL,
    item_name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'General',
    stock_count INTEGER NOT NULL DEFAULT 0 CHECK (stock_count >= 0),
    threshold INTEGER NOT NULL DEFAULT 8 CHECK (threshold >= 0),
    demand_ema REAL NOT NULL DEFAULT 4.0,
    pending_order INTEGER NOT NULL DEFAULT 0 CHECK (pending_order >= 0),
    unit_cost REAL NOT NULL DEFAULT 15.0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rfid_tag TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('IN', 'OUT', 'RESTOCK_AI', 'ADJUST')),
    delta INTEGER NOT NULL DEFAULT 1,
    stock_after INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'WEB_UI',
    gate_id TEXT NOT NULL DEFAULT 'GATE-01',
    rssi INTEGER NOT NULL DEFAULT -48,
    notes TEXT NOT NULL DEFAULT '',
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (rfid_tag) REFERENCES products(rfid_tag) ON DELETE CASCADE
);

CREATE INDEX idx_logs_timestamp ON logs (timestamp DESC);
CREATE INDEX idx_logs_tag ON logs (rfid_tag);
