import os
import sys
# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, send_from_directory
from flask_cors import CORS
from src.models.user import db
from src.models.app_version import AppVersion, ServerConfig, DownloadLog
from src.routes.user import user_bp
from src.routes.admin import admin_bp

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), 'static'))
app.config['SECRET_KEY'] = 'asdf#FGSgvasgf$5$WGT'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Enable CORS for all routes
CORS(app)

app.register_blueprint(user_bp, url_prefix='/api')
app.register_blueprint(admin_bp, url_prefix='/api/admin')

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(os.path.dirname(__file__), 'database', 'app.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

with app.app_context():
    db.create_all()
    
    # Initialize default server configurations if they don't exist
    default_configs = [
        {
            'config_key': 'signaling_server_url',
            'config_value': 'ws://localhost:3000',
            'description': 'WebSocket URL for the signaling server'
        },
        {
            'config_key': 'stun_server_url',
            'config_value': 'stun:stun.l.google.com:19302',
            'description': 'STUN server URL for WebRTC'
        },
        {
            'config_key': 'turn_server_url',
            'config_value': '',
            'description': 'TURN server URL for WebRTC (optional)'
        },
        {
            'config_key': 'turn_server_username',
            'config_value': '',
            'description': 'TURN server username (optional)'
        },
        {
            'config_key': 'turn_server_credential',
            'config_value': '',
            'description': 'TURN server credential (optional)'
        }
    ]
    
    for config_data in default_configs:
        existing_config = ServerConfig.query.filter_by(config_key=config_data['config_key']).first()
        if not existing_config:
            new_config = ServerConfig(**config_data)
            db.session.add(new_config)
    
    db.session.commit()

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    static_folder_path = app.static_folder
    if static_folder_path is None:
            return "Static folder not configured", 404

    if path != "" and os.path.exists(os.path.join(static_folder_path, path)):
        return send_from_directory(static_folder_path, path)
    else:
        index_path = os.path.join(static_folder_path, 'index.html')
        if os.path.exists(index_path):
            return send_from_directory(static_folder_path, 'index.html')
        else:
            return "index.html not found", 404


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

