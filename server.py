import os
import json
import logging
from datetime import datetime
from flask import Flask, request, jsonify

# Flask ilovasi
app = Flask(__name__)

# Loggersozlamasi (Desktop/Server_log.txt ga yozishi ham mumkin)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Fayl yo'llari
SERVER_DATA_FILE = "server_data.json"

def load_server_data():
    if os.path.exists(SERVER_DATA_FILE):
        try:
            with open(SERVER_DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading server data: {e}")
    return {
        "inventory": {},
        "products": {},
        "sales_history": [],
        "customers": {},
        "suppliers": {},
        "expenses": [],
        "payments": [],
        "credits": [],
        "next_sale_id": 1,
        "last_change_timestamp": 0
    }

def save_server_data(data):
    try:
        data['last_change_timestamp'] = datetime.now().timestamp()
        with open(SERVER_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        return True
    except Exception as e:
        logger.error(f"Error saving server data: {e}")
        return False

@app.route('/sync', methods=['GET', 'POST'])
def sync():
    if request.method == 'POST':
        # Kompyuterdan ma'lumotlarni qabul qilish (Full Push)
        incoming = request.json
        if not incoming:
            return jsonify({"status": "error", "message": "No data received"}), 400
        
        # 'action' bo'yicha ajratish (full_sync kutiladi)
        action = incoming.get('action')
        data = incoming.get('data')
        
        if action == 'full_sync' and data:
            if save_server_data(data):
                logger.info("Data synced successfully from Desktop.")
                return jsonify({"status": "ok", "data": data})
            else:
                return jsonify({"status": "error", "message": "Failed to save data"}), 500
        
        return jsonify({"status": "error", "message": "Invalid action"}), 400
    
    else:
        # Mobil ilovadan ma'lumotlarni so'rash (Full Pull)
        data = load_server_data()
        return jsonify({"status": "ok", "data": data})

@app.route('/full', methods=['GET'])
def get_full():
    data = load_server_data()
    return jsonify({"status": "ok", "data": data})

@app.route('/ping', methods=['GET'])
def ping():
    return jsonify({"status": "ok", "message": "Server is running"})

if __name__ == '__main__':
    # Tashqi ulanishlar uchun 0.0.0.0 da ishga tushirish
    app.run(host='0.0.0.0', port=5000, debug=False)
