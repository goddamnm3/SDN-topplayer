import os

class Config:
    SECRET_KEY = 'sdn-esports-secret-key'
    RYU_API_URL = 'http://127.0.0.1:8080'
    SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'scripts')
    LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    
    # Refresh rate for stats (seconds)
    POLL_INTERVAL = 1.0
    
    # Credentials
    USERS = {
        'player': 'player',
        'attacker': 'attacker',
        'admin': 'admin'
    }
