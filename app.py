from flask import Flask, render_template, jsonify, request, session, redirect, url_for
from mesa import Agent, Model
from mesa.datacollection import DataCollector
import threading
import time
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import os
import json


app = Flask(__name__)
app.secret_key = 'smart-home-secret-key'

# --- Login required decorator ---
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- Simulation list page ---
@app.route('/simulations')
@login_required
def simulations():
    return render_template('simulations.html', active_page='simulations')


@app.route('/api/simulations', methods=['GET'])
@login_required
def api_list_simulations():
    # Example: load all JSON files from a folder
    sims = []
    folder = 'saved_simulations'
    if os.path.exists(folder):
        for fname in os.listdir(folder):
            if fname.endswith('.json'):
                with open(os.path.join(folder, fname)) as f:
                    sim = json.load(f)
                    sim['id'] = fname.replace('.json','')
                    sims.append(sim)
    return jsonify(sims)

@app.route('/api/simulations/<sim_id>', methods=['GET'])
@login_required
def api_get_simulation(sim_id):
    folder = 'saved_simulations'
    path = os.path.join(folder, f'{sim_id}.json')
    if os.path.exists(path):
        with open(path) as f:
            sim = json.load(f)
            sim['id'] = sim_id
            return jsonify(sim)
    return jsonify({'error': 'Not found'}), 404

## --- Device edit/PUT (status or other fields) ---

# --- Save simulation data ---
@app.route('/api/save_simulation', methods=['POST'])
@login_required
def api_save_simulation():
    import datetime
    data = request.get_json()
    # Save comprehensive simulation data as JSON
    try:
        folder = 'saved_simulations'
        if not os.path.exists(folder):
            os.makedirs(folder)
        sim_id = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
        
        # Get current model state for comprehensive saving
        current_state = model.get_state() if model else {}
        
        sim_data = {
            'date': sim_id,
            'energy_history': data.get('energy_history', []),
            'device_counts': data.get('device_counts', []),
            'total_energy_saved': current_state.get('total_energy_saved', 0),
            'efficiency_percentage': current_state.get('efficiency_percentage', 0),
            'switching_events': current_state.get('switching_events', []),
            'peak_usage_count': current_state.get('peak_usage_count', 0),
            'smart_switching_enabled': current_state.get('smart_switching', True),
            'energy_threshold': current_state.get('energy_threshold', 12),
            'time_mode': current_state.get('time_mode', 'both'),
            'simulation_steps': len(data.get('energy_history', [])),
            'devices_used': len(current_state.get('devices', [])),
            'max_energy_usage': max(data.get('energy_history', [0])),
            'avg_energy_usage': sum(data.get('energy_history', [])) / max(len(data.get('energy_history', [])), 1),
            'device_name_energy_map': current_state.get('device_name_energy_map', {})
        }
        
        # Get device info from current simulation or database
        if current_state.get('devices'):
            sim_data['devices'] = current_state['devices']
        else:
            # Fallback to database
            db = get_db()
            devices = db.execute('SELECT * FROM devices').fetchall()
            db.close()
            sim_data['devices'] = [dict(row) for row in devices]
        
        with open(os.path.join(folder, f'{sim_id}.json'), 'w') as f:
            json.dump(sim_data, f, indent=2)
        return jsonify({'success': True, 'simulation_id': sim_id})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})
# --- Device CRUD API ---
@app.route('/api/devices', methods=['GET'])
@login_required
def api_list_devices():
    db = get_db()
    devices = db.execute('SELECT * FROM devices').fetchall()
    db.close()
    return jsonify([dict(row) for row in devices])

@app.route('/api/devices', methods=['POST'])
@login_required
def api_add_device():
    data = request.get_json()
    db = get_db()
    db.execute('''INSERT INTO devices (name, device_type, energy_use, status, time_preference, priority, essential) 
                  VALUES (?, ?, ?, ?, ?, ?, ?)''',
               (data['name'], data['device_type'], data['energy_use'], data.get('status', 0),
                data.get('time_preference', 'both'), data.get('priority', 3), data.get('essential', 0)))
    db.commit()
    db.close()
    return jsonify({'success': True})

@app.route('/api/devices/<int:device_id>', methods=['PUT'])
@login_required
def api_edit_device(device_id):
    data = request.get_json()
    print('PUT /api/devices/<id> received:', data)  # Debug print
    db = get_db()
    fields = []
    values = []
    for field in ['name', 'device_type', 'energy_use', 'status', 'time_preference', 'priority', 'essential']:
        if field in data:
            fields.append(f"{field}=?")
            values.append(data[field])
    if fields:
        sql = f"UPDATE devices SET {', '.join(fields)} WHERE id=?"
        values.append(device_id)
        db.execute(sql, tuple(values))
        db.commit()
    db.close()
    return jsonify({'success': True})

@app.route('/api/devices/<int:device_id>', methods=['DELETE'])
@login_required
def api_delete_device(device_id):
    db = get_db()
    db.execute('DELETE FROM devices WHERE id=?', (device_id,))
    db.commit()
    db.close()
    return jsonify({'success': True})

# --- Device Catalog API (from database) ---
@app.route('/api/device_catalog', methods=['GET'])
@login_required
def api_get_device_catalog():
    """Get all devices from database for simulation selection"""
    time_filter = request.args.get('time', 'both')  # 'day', 'night', or 'both'
    
    db = get_db()
    if time_filter in ['day', 'night']:
        devices = db.execute(
            'SELECT * FROM devices WHERE time_preference = ? OR time_preference = "both"',
            (time_filter,)
        ).fetchall()
    else:
        devices = db.execute('SELECT * FROM devices').fetchall()
    db.close()
    
    return jsonify([dict(row) for row in devices])

@app.route('/api/device_types', methods=['GET'])
@login_required
def api_get_device_types():
    """Get device types with their information from the static catalog for device creation"""
    device_types_info = {}
    for device_type, info in DEVICE_CATALOG.items():
        device_types_info[device_type] = {
            'energy': info.get('energy', 2),
            'priority': info.get('priority', 3),
            'essential': info.get('essential', False),
            'category': info.get('category', 'General'),
            'probability': info.get('probability', 0.5)
        }
    return jsonify(device_types_info)

@app.route('/api/device_categories', methods=['GET'])
@login_required
def api_get_device_categories():
    """Get devices grouped by categories from database"""
    time_filter = request.args.get('time', 'both')
    
    db = get_db()
    if time_filter in ['day', 'night']:
        devices = db.execute(
            'SELECT * FROM devices WHERE time_preference = ? OR time_preference = "both"',
            (time_filter,)
        ).fetchall()
    else:
        devices = db.execute('SELECT * FROM devices').fetchall()
    db.close()
    
    # Group by device type or create categories based on device characteristics
    categories = {}
    for device in devices:
        device_dict = dict(device)
        # Use the static catalog to get category info if available
        catalog_info = DEVICE_CATALOG.get(device_dict['device_type'], {})
        category = catalog_info.get('category', 'Custom Devices')
        
        if category not in categories:
            categories[category] = []
        
        categories[category].append({
            'id': device_dict['id'],
            'name': device_dict['name'],
            'device_type': device_dict['device_type'],
            'energy': device_dict['energy_use'],
            'priority': device_dict.get('priority', 3),
            'essential': bool(device_dict.get('essential', 0)),
            'time_preference': device_dict.get('time_preference', 'both')
        })
    
    return jsonify(categories)

# --- Main app pages ---

@app.route('/devices')
@login_required
def devices():
    return render_template('devices.html', active_page='devices')

@app.route('/simulation')



@app.route('/simulation')
@login_required
def simulation():
    return render_template('simulation.html', active_page='simulation')

# --- Authentication routes ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        try:
            db.execute('INSERT INTO users (username, password) VALUES (?, ?)',
                       (username, generate_password_hash(password)))
            db.commit()
            db.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            db.close()
            return 'Username already exists!'
    return render_template("register.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        db.close()
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            return 'Invalid credentials!'
    return render_template("login.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# SQLite3 setup
def get_db():
    conn = sqlite3.connect('smart_home.db')
    conn.row_factory = sqlite3.Row
    return conn

# User authentication helpers
def create_user_table():
    db = get_db()
    db.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )''')
    db.commit()
    db.close()

create_user_table()

# Device management table
def create_device_table():
    db = get_db()
    db.execute('''CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        device_type TEXT NOT NULL,
        energy_use INTEGER NOT NULL,
        status INTEGER DEFAULT 0,
        time_preference TEXT DEFAULT 'both',
        priority INTEGER DEFAULT 3,
        essential INTEGER DEFAULT 0
    )''')
    db.commit()
    
    # Add new columns to existing table if they don't exist
    try:
        db.execute('ALTER TABLE devices ADD COLUMN time_preference TEXT DEFAULT "both"')
        db.commit()
    except:
        pass  # Column already exists
    
    try:
        db.execute('ALTER TABLE devices ADD COLUMN priority INTEGER DEFAULT 3')
        db.commit()
    except:
        pass  # Column already exists
    
    try:
        db.execute('ALTER TABLE devices ADD COLUMN essential INTEGER DEFAULT 0')
        db.commit()
    except:
        pass  # Column already exists
    
    db.close()

create_device_table()

# Add some sample devices if the table is empty
def add_sample_devices():
    db = get_db()
    existing_devices = db.execute('SELECT COUNT(*) as count FROM devices').fetchone()
    
    if existing_devices['count'] == 0:
        sample_devices = [
            ('Living Room Light', 'LED Light', 1, 0, 'both', 4, 0),
            ('Bedroom Light', 'LED Light', 1, 0, 'night', 4, 0),
            ('Kitchen Light', 'LED Light', 2, 0, 'both', 4, 0),
            ('Main AC', 'Air Conditioner', 15, 0, 'day', 2, 0),
            ('Bedroom AC', 'Air Conditioner', 12, 0, 'night', 2, 0),
            ('Kitchen Refrigerator', 'Refrigerator', 4, 1, 'both', 1, 1),
            ('Washing Machine', 'Washing Machine', 8, 0, 'day', 2, 0),
            ('Living Room TV', 'Television', 4, 0, 'both', 3, 0),
            ('Home Router', 'Router', 1, 1, 'both', 2, 1),
            ('Water Heater', 'Water Heater', 18, 0, 'both', 1, 1),
            ('Microwave', 'Microwave', 8, 0, 'both', 3, 0),
            ('Coffee Maker', 'Coffee Maker', 4, 0, 'day', 4, 0),
            ('Security System', 'Security System', 2, 1, 'both', 1, 1),
            ('Smart Thermostat', 'Smart Thermostat', 1, 1, 'both', 2, 0),
            ('Ceiling Fan', 'Ceiling Fan', 2, 0, 'both', 3, 0)
        ]
        
        for device in sample_devices:
            db.execute('''INSERT INTO devices (name, device_type, energy_use, status, time_preference, priority, essential) 
                         VALUES (?, ?, ?, ?, ?, ?, ?)''', device)
        
        db.commit()
        print(f"Added {len(sample_devices)} sample devices to the database.")
    
    db.close()

add_sample_devices()

# Device catalog with comprehensive list of smart home devices
DEVICE_CATALOG = {
    # Lighting
    "LED Light": {"energy": 1, "probability": 0.4, "priority": 4, "essential": False, "category": "Lighting"},
    "Fluorescent Light": {"energy": 2, "probability": 0.4, "priority": 4, "essential": False, "category": "Lighting"},
    "Smart Bulb": {"energy": 1, "probability": 0.5, "priority": 4, "essential": False, "category": "Lighting"},
    "Ceiling Fan Light": {"energy": 2, "probability": 0.3, "priority": 4, "essential": False, "category": "Lighting"},
    "Outdoor Light": {"energy": 3, "probability": 0.2, "priority": 3, "essential": False, "category": "Lighting"},
    
    # Kitchen Appliances
    "Refrigerator": {"energy": 4, "probability": 0.9, "priority": 1, "essential": True, "category": "Kitchen"},
    "Freezer": {"energy": 3, "probability": 0.9, "priority": 1, "essential": True, "category": "Kitchen"},
    "Microwave": {"energy": 8, "probability": 0.2, "priority": 3, "essential": False, "category": "Kitchen"},
    "Oven": {"energy": 12, "probability": 0.1, "priority": 3, "essential": False, "category": "Kitchen"},
    "Dishwasher": {"energy": 6, "probability": 0.2, "priority": 3, "essential": False, "category": "Kitchen"},
    "Coffee Maker": {"energy": 4, "probability": 0.3, "priority": 4, "essential": False, "category": "Kitchen"},
    "Toaster": {"energy": 5, "probability": 0.1, "priority": 4, "essential": False, "category": "Kitchen"},
    "Blender": {"energy": 3, "probability": 0.1, "priority": 4, "essential": False, "category": "Kitchen"},
    "Electric Kettle": {"energy": 6, "probability": 0.2, "priority": 4, "essential": False, "category": "Kitchen"},
    "Food Processor": {"energy": 4, "probability": 0.1, "priority": 4, "essential": False, "category": "Kitchen"},
    "Garbage Disposal": {"energy": 3, "probability": 0.1, "priority": 4, "essential": False, "category": "Kitchen"},
    
    # HVAC Systems
    "Air Conditioner": {"energy": 15, "probability": 0.3, "priority": 2, "essential": False, "category": "HVAC"},
    "Electric Heater": {"energy": 12, "probability": 0.3, "priority": 2, "essential": False, "category": "HVAC"},
    "Heat Pump": {"energy": 10, "probability": 0.4, "priority": 2, "essential": False, "category": "HVAC"},
    "Ceiling Fan": {"energy": 2, "probability": 0.5, "priority": 3, "essential": False, "category": "HVAC"},
    "Exhaust Fan": {"energy": 1, "probability": 0.3, "priority": 4, "essential": False, "category": "HVAC"},
    "Humidifier": {"energy": 2, "probability": 0.4, "priority": 3, "essential": False, "category": "HVAC"},
    "Dehumidifier": {"energy": 3, "probability": 0.4, "priority": 3, "essential": False, "category": "HVAC"},
    "Air Purifier": {"energy": 2, "probability": 0.6, "priority": 3, "essential": False, "category": "HVAC"},
    
    # Laundry
    "Washing Machine": {"energy": 8, "probability": 0.2, "priority": 2, "essential": False, "category": "Laundry"},
    "Dryer": {"energy": 12, "probability": 0.2, "priority": 2, "essential": False, "category": "Laundry"},
    "Iron": {"energy": 5, "probability": 0.1, "priority": 4, "essential": False, "category": "Laundry"},
    
    # Electronics & Entertainment
    "Television": {"energy": 4, "probability": 0.4, "priority": 3, "essential": False, "category": "Entertainment"},
    "Sound System": {"energy": 3, "probability": 0.3, "priority": 4, "essential": False, "category": "Entertainment"},
    "Gaming Console": {"energy": 5, "probability": 0.3, "priority": 4, "essential": False, "category": "Entertainment"},
    "Computer": {"energy": 3, "probability": 0.6, "priority": 3, "essential": False, "category": "Electronics"},
    "Laptop": {"energy": 1, "probability": 0.7, "priority": 3, "essential": False, "category": "Electronics"},
    "Router": {"energy": 1, "probability": 0.95, "priority": 2, "essential": True, "category": "Electronics"},
    "Printer": {"energy": 2, "probability": 0.1, "priority": 4, "essential": False, "category": "Electronics"},
    "Monitor": {"energy": 2, "probability": 0.5, "priority": 3, "essential": False, "category": "Electronics"},
    "Smart Speaker": {"energy": 1, "probability": 0.6, "priority": 4, "essential": False, "category": "Electronics"},
    
    # Water Systems
    "Water Heater": {"energy": 18, "probability": 0.3, "priority": 1, "essential": True, "category": "Water"},
    "Water Pump": {"energy": 6, "probability": 0.2, "priority": 2, "essential": True, "category": "Water"},
    "Pool Pump": {"energy": 8, "probability": 0.4, "priority": 3, "essential": False, "category": "Water"},
    "Jacuzzi": {"energy": 15, "probability": 0.1, "priority": 4, "essential": False, "category": "Water"},
    
    # Security & Safety
    "Security System": {"energy": 2, "probability": 0.9, "priority": 1, "essential": True, "category": "Security"},
    "Smoke Detector": {"energy": 1, "probability": 0.99, "priority": 1, "essential": True, "category": "Safety"},
    "Carbon Monoxide Detector": {"energy": 1, "probability": 0.99, "priority": 1, "essential": True, "category": "Safety"},
    "Smart Lock": {"energy": 1, "probability": 0.8, "priority": 2, "essential": False, "category": "Security"},
    "Security Camera": {"energy": 2, "probability": 0.9, "priority": 2, "essential": False, "category": "Security"},
    "Motion Sensor": {"energy": 1, "probability": 0.3, "priority": 3, "essential": False, "category": "Security"},
    
    # Personal Care
    "Hair Dryer": {"energy": 6, "probability": 0.1, "priority": 4, "essential": False, "category": "Personal Care"},
    "Electric Toothbrush": {"energy": 1, "probability": 0.2, "priority": 4, "essential": False, "category": "Personal Care"},
    "Electric Shaver": {"energy": 2, "probability": 0.1, "priority": 4, "essential": False, "category": "Personal Care"},
    
    # Home Automation
    "Smart Thermostat": {"energy": 1, "probability": 0.8, "priority": 2, "essential": False, "category": "Automation"},
    "Smart Switch": {"energy": 1, "probability": 0.5, "priority": 4, "essential": False, "category": "Automation"},
    "Smart Plug": {"energy": 1, "probability": 0.4, "priority": 4, "essential": False, "category": "Automation"},
    "Smart Doorbell": {"energy": 2, "probability": 0.7, "priority": 3, "essential": False, "category": "Automation"},
    
    # Garage & Outdoor
    "Garage Door Opener": {"energy": 3, "probability": 0.1, "priority": 3, "essential": False, "category": "Garage"},
    "Electric Car Charger": {"energy": 25, "probability": 0.2, "priority": 2, "essential": False, "category": "Garage"},
    "Lawn Mower": {"energy": 8, "probability": 0.05, "priority": 4, "essential": False, "category": "Outdoor"},
    "Sprinkler System": {"energy": 4, "probability": 0.2, "priority": 3, "essential": False, "category": "Outdoor"},
    
    # Health & Fitness
    "Treadmill": {"energy": 10, "probability": 0.1, "priority": 4, "essential": False, "category": "Fitness"},
    "Exercise Bike": {"energy": 6, "probability": 0.1, "priority": 4, "essential": False, "category": "Fitness"},
    "Air Quality Monitor": {"energy": 1, "probability": 0.9, "priority": 3, "essential": False, "category": "Health"},
    
    # Miscellaneous
    "Vacuum Cleaner": {"energy": 7, "probability": 0.1, "priority": 3, "essential": False, "category": "Cleaning"},
    "Robot Vacuum": {"energy": 4, "probability": 0.2, "priority": 3, "essential": False, "category": "Cleaning"},
    "Aquarium": {"energy": 3, "probability": 0.9, "priority": 2, "essential": False, "category": "Pets"},
    "Space Heater": {"energy": 9, "probability": 0.2, "priority": 3, "essential": False, "category": "Heating"},
    "Electric Fireplace": {"energy": 8, "probability": 0.2, "priority": 4, "essential": False, "category": "Heating"},
    "Sewing Machine": {"energy": 3, "probability": 0.05, "priority": 4, "essential": False, "category": "Crafts"}
}

# Advanced Mesa Model
class SmartDevice(Agent):
    def __init__(self, model, device_type, energy_use=None, priority=None, essential=None):
        super().__init__(model)
        self.device_type = device_type
        
        # Get device characteristics from catalog, or use defaults
        device_info = DEVICE_CATALOG.get(device_type, {})
        self.energy_use = energy_use if energy_use is not None else device_info.get('energy', 2)
        self.priority = priority if priority is not None else device_info.get('priority', 3)
        self.essential = essential if essential is not None else device_info.get('essential', False)
        self.probability = device_info.get('probability', 0.5)
        self.category = device_info.get('category', 'General')
        
        self.active = False
        self.total_energy_consumed = 0
        self.smart_turned_off = False  # Track if turned off by smart switching
        self.off_time = 0  # How long device has been off due to smart switching

    def step(self, current_time_mode='both'):
        # If device was smart-turned-off, gradually allow it to turn back on
        if self.smart_turned_off:
            self.off_time += 1
            # After 3 steps, allow device to naturally turn on again
            if self.off_time > 3:
                self.smart_turned_off = False
                self.off_time = 0
            else:
                # Don't change state while smart-switched off
                if self.active:
                    self.total_energy_consumed += self.energy_use
                return
        
        # Adjust probability based on time preference
        base_probability = self.probability
        time_preference = getattr(self, 'time_preference', 'both')
        
        # Modify probability based on time appropriateness
        if time_preference != 'both' and time_preference != current_time_mode:
            # Device is being used outside preferred time - reduce probability of being on
            adjusted_probability = base_probability * 0.3
        elif time_preference == current_time_mode:
            # Device is in preferred time - increase probability of being on
            adjusted_probability = base_probability * 1.5
        else:
            # Device works both times - use base probability
            adjusted_probability = base_probability
        
        # Ensure probability stays within valid range
        adjusted_probability = min(max(adjusted_probability, 0.0), 1.0)
        
        # Natural device state changes based on time-adjusted probability
        if self.random.random() < adjusted_probability:
            self.active = not self.active
            
        if self.active:
            self.total_energy_consumed += self.energy_use


    def smart_turn_off(self):
        """Turn off device due to smart switching"""
        if not self.essential and self.active:
            self.active = False
            self.smart_turned_off = True
            self.off_time = 0
            return self.energy_use  # Return energy saved
        return 0

    def to_dict(self):
        return {
            "device_type": self.device_type,
            "device_name": getattr(self, 'device_name', self.device_type),
            "db_id": getattr(self, 'db_id', None),
            "energy_use": self.energy_use,
            "active": self.active,
            "total_energy": self.total_energy_consumed,
            "priority": getattr(self, 'priority', 2),
            "essential": getattr(self, 'essential', False),
            "smart_turned_off": getattr(self, 'smart_turned_off', False),
            "category": getattr(self, 'category', 'General'),
            "probability": getattr(self, 'probability', 0.5),
            "time_preference": getattr(self, 'time_preference', 'both')
        }

class SmartHomeModel(Model):
    def __init__(self, N=4, grid_width=5, grid_height=5, smart_switching=True, energy_threshold=12, 
                 selected_devices=None, time_mode='both'):
        super().__init__()
        self.device_agents = set()
        self.grid_width = grid_width
        self.grid_height = grid_height
        self.smart_switching = smart_switching
        self.energy_threshold = energy_threshold
        self.energy_saved = 0
        self.total_energy_saved = 0
        self.switching_events = []
        self.peak_usage_count = 0
        self.time_mode = time_mode
        
        # Create devices from database selection or default
        if selected_devices is None:
            # Get devices from database
            db = get_db()
            if time_mode in ['day', 'night']:
                devices = db.execute(
                    'SELECT * FROM devices WHERE time_preference = ? OR time_preference = "both" LIMIT ?',
                    (time_mode, N)
                ).fetchall()
            else:
                devices = db.execute('SELECT * FROM devices LIMIT ?', (N,)).fetchall()
            db.close()
            
            # Convert to device list format
            selected_devices = []
            for device_row in devices:
                device_dict = dict(device_row)
                selected_devices.append({
                    'id': device_dict['id'],
                    'name': device_dict['name'],
                    'device_type': device_dict['device_type'],
                    'energy_use': device_dict['energy_use'],
                    'priority': device_dict.get('priority', 3),
                    'essential': bool(device_dict.get('essential', 0)),
                    'time_preference': device_dict.get('time_preference', 'both'),
                    'count': 1
                })
        
        # Create SmartDevice agents from selected devices
        for device_info in selected_devices:
            count = device_info.get('count', 1)
            for _ in range(count):
                device = SmartDevice(
                    self, 
                    device_info['device_type'],
                    energy_use=device_info['energy_use'],
                    priority=device_info.get('priority', 3),
                    essential=device_info.get('essential', False)
                )
                device.db_id = device_info.get('id')
                device.device_name = device_info.get('name', device_info['device_type'])
                device.time_preference = device_info.get('time_preference', 'both')
                self.device_agents.add(device)
            
        self.datacollector = DataCollector(
            model_reporters={"Total Energy": self.compute_total_energy},
            agent_reporters={"Active": "active", "Energy": "energy_use"}
        )

    def compute_total_energy(self):
        return sum(agent.energy_use for agent in self.device_agents if agent.active)

    def step(self):
        import datetime
        
        # Get current time for realistic behavior
        current_hour = datetime.datetime.now().hour
        is_day_time = 6 <= current_hour < 18
        current_time_mode = 'day' if is_day_time else 'night'
        
        # First, let all devices perform their natural behavior
        for agent in self.device_agents:
            agent.step(current_time_mode)
        
        # Apply smart switching logic
        if self.smart_switching:
            current_energy = self.compute_total_energy()
            
            # Check if we're exceeding the threshold
            if current_energy > self.energy_threshold:
                self.peak_usage_count += 1
                energy_to_save = current_energy - self.energy_threshold
                
                # Get active, non-essential devices sorted by priority and energy usage
                # Consider time preferences in smart switching
                switchable_devices = [
                    agent for agent in self.device_agents 
                    if agent.active and not agent.essential and not agent.smart_turned_off
                ]
                
                # Filter devices based on time preferences for more intelligent switching
                time_appropriate_devices = []
                time_inappropriate_devices = []
                
                for agent in switchable_devices:
                    time_pref = getattr(agent, 'time_preference', 'both')
                    if time_pref == 'both' or time_pref == current_time_mode:
                        time_appropriate_devices.append(agent)
                    else:
                        # Devices being used outside their preferred time are candidates for switching
                        time_inappropriate_devices.append(agent)
                
                # Prioritize switching off devices used outside their preferred time
                priority_switch_list = time_inappropriate_devices + time_appropriate_devices
                
                # Sort by priority (higher priority number = turn off first), then by energy usage
                priority_switch_list.sort(key=lambda a: (-a.priority, -a.energy_use))
                
                energy_saved_this_step = 0
                devices_switched_off = []
                
                for agent in priority_switch_list:
                    if energy_saved_this_step >= energy_to_save:
                        break
                    
                    saved = agent.smart_turn_off()
                    if saved > 0:
                        energy_saved_this_step += saved
                        self.energy_saved += saved
                        self.total_energy_saved += saved
                        devices_switched_off.append(getattr(agent, 'device_name', agent.device_type))
                
                # Log switching event with time context
                if devices_switched_off:
                    current_step = len(self.switching_events) + 1
                    self.switching_events.append({
                        'step': current_step,
                        'devices_turned_off': devices_switched_off,
                        'energy_saved': energy_saved_this_step,
                        'peak_usage': current_energy,
                        'threshold': self.energy_threshold,
                        'time_mode': current_time_mode,
                        'hour': current_hour
                    })
        
        self.datacollector.collect(self)

    def get_state(self):
        import datetime
        
        # For pie chart: collect total energy consumed per device type
        device_energy_map = {}
        device_name_energy_map = {}
        for agent in self.device_agents:
            device_type = agent.device_type
            device_name = getattr(agent, 'device_name', device_type)
            
            device_energy_map[device_type] = device_energy_map.get(device_type, 0) + agent.total_energy_consumed
            device_name_energy_map[device_name] = device_name_energy_map.get(device_name, 0) + agent.total_energy_consumed
        
        total_energy_consumed = sum(agent.total_energy_consumed for agent in self.device_agents)
        
        # Calculate smart switching statistics
        active_devices = sum(1 for agent in self.device_agents if agent.active)
        smart_switched_devices = sum(1 for agent in self.device_agents if agent.smart_turned_off)
        
        # Get current time info
        current_hour = datetime.datetime.now().hour
        is_day_time = 6 <= current_hour < 18
        current_time_mode = 'day' if is_day_time else 'night'
        
        # Calculate time-based statistics
        day_devices = sum(1 for agent in self.device_agents 
                         if getattr(agent, 'time_preference', 'both') in ['day', 'both'])
        night_devices = sum(1 for agent in self.device_agents 
                           if getattr(agent, 'time_preference', 'both') in ['night', 'both'])
        
        return {
            "devices": [agent.to_dict() for agent in self.device_agents],
            "total_energy": self.compute_total_energy(),
            "device_energy_map": device_energy_map,
            "device_name_energy_map": device_name_energy_map,
            "total_energy_consumed": total_energy_consumed,
            "energy_saved": self.energy_saved,
            "total_energy_saved": self.total_energy_saved,
            "smart_switching": self.smart_switching,
            "energy_threshold": self.energy_threshold,
            "active_devices": active_devices,
            "smart_switched_devices": smart_switched_devices,
            "peak_usage_count": self.peak_usage_count,
            "switching_events": self.switching_events[-10:] if self.switching_events else [],  # Last 10 events
            "efficiency_percentage": round((self.total_energy_saved / max(total_energy_consumed + self.total_energy_saved, 1)) * 100, 2),
            "current_time_mode": current_time_mode,
            "current_hour": current_hour,
            "time_mode": getattr(self, 'time_mode', 'both'),
            "day_devices_count": day_devices,
            "night_devices_count": night_devices
        }

model = SmartHomeModel()
auto_mode = False
auto_thread = None

# Flask API Endpoints


@app.route("/", methods=["GET", "POST"])
@login_required
def dashboard():
    return render_template("index.html", active_page="dashboard")

@app.route("/api/state")
@login_required
def get_state():
    return jsonify(model.get_state())

@app.route("/api/step", methods=["POST"])
@login_required
def step():
    global model
    model.step()
    return jsonify(model.get_state())

@app.route("/api/reset", methods=["POST"])
@login_required
def reset():
    global model, auto_mode, auto_thread
    model = SmartHomeModel()
    auto_mode = False
    if auto_thread and auto_thread.is_alive():
        auto_thread = None
    return jsonify(model.get_state())

@app.route("/api/configure", methods=["POST"])
@login_required
def configure():
    global model, auto_mode, auto_thread
    data = request.get_json()
    
    # Handle different configuration formats
    selected_devices = None
    device_count = 4
    time_mode = data.get('time_mode', 'both')
    
    if 'selected_devices' in data:
        # New format: specific device selection from database
        selected_devices = data.get('selected_devices', [])
        device_count = sum(device.get('count', 1) for device in selected_devices)
    elif 'selected_device_ids' in data:
        # Format: device IDs from database with counts
        device_ids = data.get('selected_device_ids', [])
        db = get_db()
        selected_devices = []
        
        for device_id_info in device_ids:
            device_id = device_id_info.get('id') if isinstance(device_id_info, dict) else device_id_info
            count = device_id_info.get('count', 1) if isinstance(device_id_info, dict) else 1
            
            device_row = db.execute('SELECT * FROM devices WHERE id = ?', (device_id,)).fetchone()
            if device_row:
                selected_devices.append({
                    'id': device_row['id'],
                    'name': device_row['name'],
                    'device_type': device_row['device_type'],
                    'energy_use': device_row['energy_use'],
                    'priority': device_row.get('priority', 3),
                    'essential': bool(device_row.get('essential', 0)),
                    'time_preference': device_row.get('time_preference', 'both'),
                    'count': count
                })
        db.close()
        device_count = sum(device.get('count', 1) for device in selected_devices)
    else:
        # Use default devices from database
        device_count = int(data.get("device_count", 4))
    
    grid_width = int(data.get("grid_width", 5))
    grid_height = int(data.get("grid_height", 5))
    smart_switching = data.get("smart_switching", True)
    energy_threshold = int(data.get("energy_threshold", 12))
    
    model = SmartHomeModel(
        N=device_count, 
        grid_width=grid_width, 
        grid_height=grid_height,
        smart_switching=smart_switching,
        energy_threshold=energy_threshold,
        selected_devices=selected_devices,
        time_mode=time_mode
    )
    auto_mode = False
    if auto_thread and auto_thread.is_alive():
        auto_thread = None
    return jsonify(model.get_state())

# Auto simulation endpoints
def auto_simulation_loop():
    global auto_mode, model
    while auto_mode:
        model.step()
        time.sleep(1)  # 1 second per step

@app.route("/api/auto_start", methods=["POST"])
@login_required
def auto_start():
    global auto_mode, auto_thread
    if not auto_mode:
        auto_mode = True
        auto_thread = threading.Thread(target=auto_simulation_loop, daemon=True)
        auto_thread.start()
    return jsonify({"auto_mode": True})

@app.route("/api/auto_stop", methods=["POST"])
@login_required
def auto_stop():
    global auto_mode
    auto_mode = False
    return jsonify({"auto_mode": False})

@app.route("/api/toggle_device", methods=["POST"])
@login_required
def toggle_device():
    global model
    data = request.get_json()
    device_type = data.get('device_type')
    device_index = data.get('device_index', 0)
    
    # Find the device in the simulation model
    devices_of_type = [agent for agent in model.device_agents if agent.device_type == device_type]
    
    if device_index < len(devices_of_type):
        device = devices_of_type[device_index]
        # Toggle the device state
        device.active = not device.active
        # Reset smart switching flags when manually toggled
        device.smart_turned_off = False
        device.off_time = 0
        
        return jsonify({
            'success': True, 
            'device_type': device_type,
            'new_status': device.active,
            'message': f'{device_type} turned {"on" if device.active else "off"}'
        })
    else:
        return jsonify({'success': False, 'error': 'Device not found'}), 404

if __name__ == "__main__":
    app.run(debug=True)
