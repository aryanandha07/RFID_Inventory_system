from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'nexus_123'

def get_db_connection():
    conn = sqlite3.connect('inventory.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    conn = get_db_connection()
    products_raw = conn.execute('SELECT * FROM products').fetchall()
    
    products = []
    for row in products_raw:
        p = dict(row)
        tag = p['rfid_tag']
        # AI LOGIC: Count how many times this tag was scanned 'OUT'
        usage = conn.execute("SELECT COUNT(*) FROM logs WHERE rfid_tag = ? AND action = 'OUT'", (tag,)).fetchone()[0]
        p['velocity'] = usage 
        # Forecast Calculation
        p['forecast'] = round(p['stock_count'] / usage, 1) if usage > 0 else "Stable"
        products.append(p)

    logs = conn.execute('SELECT * FROM logs ORDER BY timestamp DESC LIMIT 8').fetchall()
    in_total = conn.execute("SELECT COUNT(*) FROM logs WHERE action = 'IN'").fetchone()[0]
    out_total = conn.execute("SELECT COUNT(*) FROM logs WHERE action = 'OUT'").fetchone()[0]
    conn.close()
    return render_template('index.html', products=products, logs=logs, in_count=in_total, out_count=out_total)

@app.route('/scan/<tag_id>/<action>')
def scan(tag_id, action):
    conn = get_db_connection()
    if action == 'IN':
        conn.execute('UPDATE products SET stock_count = stock_count + 1 WHERE rfid_tag = ?', (tag_id,))
    else:
        conn.execute('UPDATE products SET stock_count = max(0, stock_count - 1) WHERE rfid_tag = ?', (tag_id,))
    
    conn.execute('INSERT INTO logs (rfid_tag, action) VALUES (?, ?)', (tag_id, action))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)