import sounddevice as sd
import numpy as np
import soundfile as sf
import os
import random
import time
import threading
import json
import requests
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_socketio import SocketIO
from werkzeug.utils import secure_filename

# --- CONFIGURATION & CONSTANTES ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SONS_DIR = os.path.join(BASE_DIR, 'sons')
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')
ALLOWED_EXTENSIONS = {'wav', 'mp3', 'ogg', 'flac'}

DEFAULT_CONFIG = {
    "seuil_facteur": 15.0,
    "delai_anti_rebond": 1.5,
    "duree_max_son": 2.0,
    "troll_mode": False
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r') as f:
                return {**DEFAULT_CONFIG, **json.load(f)}
        except: return DEFAULT_CONFIG
    return DEFAULT_CONFIG

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=4)

# --- MOTEUR AUDIO (SINGLETON) ---
class AudioEngine:
    def __init__(self):
        self.config = load_config()
        self.running = False
        self.sons_charges = []
        self.playlist = []
        self.temps_fin_lecture = 0
        self.dernier_declenchement = 0
        self.bruit_ambiant = 0.0001
        self.seuil = 0.001
        self.socketio = None

    def load_sounds(self):
        self.sons_charges = []
        if not os.path.exists(SONS_DIR):
            os.makedirs(SONS_DIR)
        
        for f in os.listdir(SONS_DIR):
            if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                chemin = os.path.join(SONS_DIR, f)
                try:
                    data, sr = sf.read(chemin)
                    duree_max = self.config['duree_max_son']
                    if len(data) / sr > duree_max:
                        data = data[:int(duree_max * sr)]
                    self.sons_charges.append({'nom': f, 'data': data, 'sr': sr})
                except Exception as e:
                    print(f"Erreur chargement {f}: {e}")
        self.playlist = []
        return len(self.sons_charges)

    def calibrate(self):
        fs = 44100
        rec = sd.rec(int(2 * fs), samplerate=fs, channels=1, dtype='float32')
        sd.wait()
        self.bruit_ambiant = np.sqrt(np.mean(rec**2))
        self.seuil = self.bruit_ambiant * self.config['seuil_facteur']
        if self.socketio:
            self.socketio.emit('status', {'message': f'Calibration terminée. Seuil: {self.seuil:.5f}'})

    def callback(self, indata, frames, time_info, status):
        if not self.running: return
        maintenant = time.time()
        niveau = np.sqrt(np.mean(indata**2))
        
        if self.socketio and random.random() < 0.2:
            self.socketio.emit('volume', {'level': float(niveau), 'seuil': float(self.seuil)})

        if maintenant < self.temps_fin_lecture: return

        if niveau > self.seuil and (maintenant - self.dernier_declenchement) > self.config['delai_anti_rebond']:
            self.dernier_declenchement = maintenant
            if not self.sons_charges: return

            if not self.playlist:
                self.playlist = list(self.sons_charges)
                random.shuffle(self.playlist)
            
            son = self.playlist.pop(0)
            data = son['data'].copy()
            sr = son['sr']
            
            if self.config.get('troll_mode'):
                data *= random.uniform(0.7, 1.8)
                sr = int(sr * random.uniform(0.85, 1.15))
            
            self.temps_fin_lecture = maintenant + (len(data) / sr)
            sd.play(data, samplerate=sr)
            
            if self.socketio:
                self.socketio.emit('detection', {'nom': son['nom'], 'niveau': float(niveau)})

    def run(self):
        self.load_sounds()
        self.calibrate()
        self.running = True
        with sd.InputStream(callback=self.callback, channels=1, samplerate=44100, blocksize=4410):
            while self.running:
                sd.sleep(100)

engine = AudioEngine()

# --- ROUTES API ---
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
engine.socketio = socketio

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/config', methods=['GET', 'POST'])
def handle_config():
    if request.method == 'POST':
        engine.config.update(request.json)
        save_config(engine.config)
        engine.seuil = engine.bruit_ambiant * engine.config['seuil_facteur']
        return jsonify({"status": "ok"})
    return jsonify(engine.config)

@app.route('/api/calibrate', methods=['POST'])
def api_calibrate():
    threading.Thread(target=engine.calibrate, daemon=True).start()
    return jsonify({"status": "started"})

@app.route('/api/sounds', methods=['GET'])
def list_sounds():
    files = [f for f in os.listdir(SONS_DIR) if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS]
    return jsonify(files)

@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files: return jsonify({"error": "No file"}), 400
    file = request.files['file']
    if file.filename == '': return jsonify({"error": "No filename"}), 400
    if file:
        filename = secure_filename(file.filename)
        file.save(os.path.join(SONS_DIR, filename))
        engine.load_sounds()
        return jsonify({"status": "uploaded", "filename": filename})

@app.route('/api/search', methods=['GET'])
def search_sounds():
    query = request.args.get('q', 'nani')
    # Proxy vers myinstants-api (ou alternative si besoin)
    try:
        r = requests.get(f"https://myinstants-api.vercel.app/search?q={query}", timeout=5)
        return r.content, r.status_code, r.headers.items()
    except:
        return jsonify({"results": []})

@app.route('/api/import', methods=['POST'])
def import_sound():
    data = request.json
    url = data.get('url')
    name = secure_filename(data.get('name', 'imported_sound.mp3'))
    if not url: return jsonify({"error": "No URL"}), 400
    
    try:
        r = requests.get(url, stream=True)
        with open(os.path.join(SONS_DIR, name), 'wb') as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        engine.load_sounds()
        return jsonify({"status": "imported", "name": name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    threading.Thread(target=engine.run, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
