# Smart Home Multi-Agent Energy Management System

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Flask](https://img.shields.io/badge/Flask-2.3-green.svg)](https://flask.palletsprojects.com/)
[![Mesa](https://img.shields.io/badge/Mesa-2.1-orange.svg)](https://mesa.readthedocs.io/)
[![License](https://img.shields.io/badge/License-MIT-red.svg)](LICENSE)

A comprehensive smart home energy management system using multi-agent coordination implemented through the Mesa framework and Flask web application. This system demonstrates intelligent device coordination and priority-based switching algorithms that achieve 25-35% energy efficiency improvements.

##  Overview

Our system addresses the growing challenge of coordinating multiple IoT devices in smart homes while optimizing energy consumption and preventing conflicts. Key features include:

- **Multi-Agent Coordination**: 100+ smart home devices modeled as intelligent agents
- **Smart Switching Algorithm**: Priority-based energy optimization with conflict resolution
- **Real-Time Analytics**: Comprehensive web dashboard with interactive visualizations
- **Time-Aware Intelligence**: Devices adapt behavior based on time preferences (day/night/both)
- **Professional Web Interface**: Responsive design built with Bootstrap 5 and Chart.js

##  Key Results

- **Energy Savings**: 33% average reduction in energy consumption
- **Peak Load Reduction**: 40% reduction in peak energy usage
- **Device Conflicts**: 87% reduction in energy conflicts
- **System Scalability**: Tested successfully with 100+ devices
- **Response Time**: Sub-2 second performance for complex simulations

##  Technology Stack

- **Backend**: Flask 2.3, Python 3.9+
- **Agent Modeling**: Mesa 2.1 Framework
- **Database**: SQLite with SQLAlchemy ORM
- **Frontend**: Bootstrap 5, Chart.js, JavaScript (ES6+)
- **Authentication**: Flask-Login with session management
- **Development**: Pipenv for dependency management

##  Prerequisites

Before you begin, ensure you have the following installed on your system:

- **Python 3.9 or higher** - [Download Python](https://www.python.org/downloads/)
- **pip** (usually comes with Python)
- **Git** - [Download Git](https://git-scm.com/downloads)
- **Modern web browser** (Chrome, Firefox, Safari, or Edge)

### Verify Installation

```bash
# Check Python version
python --version  # Should be 3.9+

# Check pip
pip --version

# Check Git
git --version
```

##  Quick Start

### Step 1: Clone the Repository

```bash
# Clone the repository
git clone https://github.com/your-username/smart-home-energy-management.git

# Navigate to project directory
cd smart-home-energy-management
```

### Step 2: Set Up Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate

# On macOS/Linux:
source venv/bin/activate

# Verify virtual environment is active (should show (venv) in prompt)
```

### Step 3: Install Dependencies

```bash
# Install required packages
pip install -r requirements.txt

# Or if using Pipenv:
pip install pipenv
pipenv install
pipenv shell
```

### Step 4: Initialize Database

```bash
# Initialize the database
python init_db.py

# This creates:
# - SQLite database file (smart_home.db)
# - User tables with sample data
# - Device catalog with 100+ devices
# - Sample simulation data
```

### Step 5: Run the Application

```bash
# Start the Flask development server
python app.py

# The application will be available at:
# http://localhost:5000
```

## 📁 Project Structure

```
smart-home-energy-management/
├── app.py                      # Main Flask application
├── requirements.txt           # Python dependencies
├── Pipfile                    # Pipenv configuration
├── README.md                  # This file
├── templates/                # HTML templates
│   ├── base.html            # Base template
│   ├── index.html           # Dashboard
│   ├── simulation.html      # Simulation interface
│   ├── devices.html         # Device management
│   ├── login.html           # Authentication
│   └── register.html        # User registration
├── saved_simulations/        # Stored simulation results
```

##  Detailed Setup Instructions

### Environment Configuration

1. **Python Environment Setup**
   ```bash
   # Ensure Python 3.9+ is installed
   python --version
   
   # Create and activate virtual environment
   python -m venv smart_home_env
   source smart_home_env/bin/activate  # macOS/Linux
   # OR
   smart_home_env\Scripts\activate     # Windows
   ```

2. **Dependency Installation**
   ```bash
   # Install core dependencies
   pip install flask==2.3.0
   pip install mesa==2.1.0
   pip install sqlalchemy==1.4.0
   pip install flask-sqlalchemy==3.0.0
   pip install flask-login==0.6.0
   pip install werkzeug==2.3.0
   
   # Or install all at once
   pip install -r requirements.txt
   ```

3. **Database Setup**
   ```bash
   # Run database initialization
   python init_db.py
   
   # Verify database creation
   ls -la smart_home.db  # Should show the database file
   ```

### Configuration Options

Create a `config.py` file for custom settings:

```python
import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///smart_home.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    DEBUG = True  # Set to False in production
    
    # Simulation settings
    DEFAULT_ENERGY_THRESHOLD = 12.0  # kW
    MAX_DEVICES_PER_SIMULATION = 100
    DEFAULT_SIMULATION_STEPS = 50
```

##  Usage Guide

### 1. User Registration and Login

1. **Access the application**: Open http://localhost:5000 in your browser
2. **Create an account**: Click "Register" and fill in your details
3. **Login**: Use your credentials to access the dashboard

### 2. Device Management

1. **View device catalog**: Navigate to "Devices" section
2. **Browse categories**: Explore 8+ device categories (Climate, Kitchen, etc.)
3. **Add devices**: Select devices for your virtual smart home
4. **Configure priorities**: Set device priorities (Critical, High, Medium, Low)
5. **Set time preferences**: Configure when devices prefer to operate

### 3. Running Simulations

1. **Configure simulation**:
   ```
   - Select 10-100 devices from your catalog
   - Set energy threshold (8-20 kW recommended)
   - Choose time mode (Day/Night/24-hour)
   - Set number of simulation steps (20-100)
   ```

2. **Monitor real-time results**:
   ```
   - Energy consumption charts update live
   - Device status shows active/inactive states
   - Switching events logged with explanations
   - Efficiency metrics calculated automatically
   ```

3. **Analyze results**:
   ```
   - View energy savings percentages
   - Compare peak usage reduction
   - Examine device category breakdowns
   - Export simulation data
   ```

### 4. Advanced Analytics

1. **Energy consumption patterns**: Line charts showing usage over time
2. **Device distribution**: Pie charts of energy use by category
3. **Switching analysis**: Detailed logs of optimization decisions
4. **Efficiency metrics**: Performance comparisons and statistics

##  API Documentation

### Authentication Endpoints

```python
POST /login
POST /register
POST /logout
```

### Simulation API

```python
# Configure new simulation
POST /api/simulation/configure
{
    "devices": [list of device IDs],
    "energy_threshold": 12.0,
    "time_mode": "day|night|both",
    "steps": 50
}

# Execute simulation step
POST /api/simulation/step

# Get simulation results
GET /api/simulation/results/{simulation_id}

# List user simulations
GET /api/simulations
```

### Device Management API

```python
# Get device catalog
GET /api/devices

# Get user devices
GET /api/user/devices

# Add device to user collection
POST /api/user/devices
{
    "device_id": 123,
    "custom_name": "Living Room AC"
}
```

##  Testing

### Run Unit Tests

```bash
# Install testing dependencies
pip install pytest pytest-flask

# Run all tests
python -m pytest

# Run with coverage
python -m pytest --cov=app

# Run specific test categories
python -m pytest tests/test_agents.py
python -m pytest tests/test_scheduler.py
python -m pytest tests/test_api.py
```

### Manual Testing Scenarios

1. **Basic Simulation Test**:
   ```bash
   # Start with 10 devices, 12kW threshold
   # Run 25 simulation steps
   # Verify energy savings > 20%
   ```

2. **Scalability Test**:
   ```bash
   # Test with 50+ devices
   # Verify response time < 2 seconds
   # Check memory usage < 200MB
   ```

3. **Stress Test**:
   ```bash
   # 100 devices, 100 steps
   # Multiple concurrent users
   # Verify system stability
   ```

## Deployment

### Local Production Setup

```bash
# Install production WSGI server
pip install gunicorn

# Run with Gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 app:app

# Or use Waitress (Windows compatible)
pip install waitress
waitress-serve --host=0.0.0.0 --port=8000 app:app
```

## 👥 Authors

- **Anish** - Agent modeling and simulation logic
- **Kabir** - Flask backend development and API design  
- **Aanson** - Database design and frontend visualization
- **Roshan** - System integration and testing

## Acknowledgments

- **Mesa Framework** community for excellent agent-based modeling tools
- **Flask** development team for the robust web framework
- **Chart.js** for powerful data visualization capabilities
- **Bootstrap** team for responsive UI components
