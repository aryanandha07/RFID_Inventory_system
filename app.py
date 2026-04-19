from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3

app = Flask(__name__)
app.secret_key = 'enterprise_level_secret_key'

def get_db_connection():
    conn = sqlite3.connect('inventory.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    conn = get_db_connection()
    # Fetch all data
    products = conn.execute('SELECT * FROM products ORDER BY item_name ASC').fetchall()
    logs = conn.execute('SELECT * FROM logs ORDER BY timestamp DESC LIMIT 8').fetchall()
    
    # Aggregates for Chart
    in_count = conn.execute("SELECT COUNT(*) FROM logs WHERE action = 'IN'").fetchone()[0]
    out_count = conn.execute("SELECT COUNT(*) FROM logs WHERE action = 'OUT'").fetchone()[0]
    conn.close()
    
    return render_template('index.html', products=products, logs=logs, 
                           in_count=in_count, out_count=out_count)

@app.route('/add_product', methods=['POST'])
def add_product():
    tag = request.form.get('rfid_tag', '').strip().upper()
    name = request.form.get('item_name', '').strip()
    try:
        stock = int(request.form.get('stock_count', 0))
    except ValueError:
        flash("Invalid Quantity: Must be a number.", "danger")
        return redirect(url_for('index'))

    if not tag or not name:
        flash("Validation Error: Tag and Name are required.", "danger")
        return redirect(url_for('index'))

    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO products (rfid_tag, item_name, stock_count, threshold) VALUES (?, ?, ?, ?)',
                     (tag, name, stock, 5))
        conn.commit()
        flash(f"Success: {name} [{tag}] initialized in database.", "success")
    except sqlite3.IntegrityError:
        flash(f"Duplicate Error: Tag {tag} already exists.", "danger")
    finally:
        conn.close()
    
    return redirect(url_for('index'))

@app.route('/scan/<tag_id>/<action>')
def scan_sim(tag_id, action):
    conn = get_db_connection()
    # Update stock but never allow less than 0
    if action == 'OUT':
        conn.execute('UPDATE products SET stock_count = max(0, stock_count - 1) WHERE rfid_tag = ?', (tag_id,))
    else:
        conn.execute('UPDATE products SET stock_count = stock_count + 1 WHERE rfid_tag = ?', (tag_id,))
    
    conn.execute('INSERT INTO logs (rfid_tag, action) VALUES (?, ?)', (tag_id, action))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/clear_logs')
def clear_logs():
    conn = get_db_connection()
    conn.execute('DELETE FROM logs')
    conn.commit()
    conn.close()
    flash("System Audit Logs have been reset.", "success")
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)