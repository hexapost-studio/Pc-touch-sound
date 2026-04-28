import sounddevice as sd
import numpy as np
import soundfile as sf
import os
import random
import time
import threading
import json
import requests
from flask import Flask, render_template, request, jsonify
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
    "troll_mode": False,
    "pack_actif": "Tous"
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

# --- MOTEUR AUDIO ---
class AudioEngine:
    def __init__(self):
        self.config = load_config()
        self.running = False
        self.packs = {"Tous": []}
        self.playlist = []
        self.temps_fin_lecture = 0
        self.dernier_declenchement = 0
        self.bruit_ambiant = 0.0001
        self.seuil = 0.001
        self.socketio = None

    def scan_packs(self):
        self.packs = {"Tous": []}
        if not os.path.exists(SONS_DIR): os.makedirs(SONS_DIR)
        
        # Scanner la racine et les sous-dossiers
        for root, dirs, files in os.walk(SONS_DIR):
            rel_path = os.path.relpath(root, SONS_DIR)
            pack_name = "Racine" if rel_path == "." else rel_path
            
            if pack_name not in self.packs:
                self.packs[pack_name] = []
                
            for f in files:
                if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                    chemin = os.path.join(root, f)
                    try:
                        data, sr = sf.read(chemin)
                        duree_max = self.config['duree_max_son']
                        if len(data) / sr > duree_max:
                            data = data[:int(duree_max * sr)]
                        
                        son_obj = {'nom': f, 'data': data, 'sr': sr, 'pack': pack_name}
                        self.packs[pack_name].append(son_obj)
                        self.packs["Tous"].append(son_obj)
                    except Exception as e:
                        print(f"Erreur chargement {f}: {e}")
        self.playlist = []

    def calibrate(self):
        fs = 44100
        try:
            rec = sd.rec(int(2 * fs), samplerate=fs, channels=1, dtype='float32')
            sd.wait()
            self.bruit_ambiant = np.sqrt(np.mean(rec**2))
            self.seuil = self.bruit_ambiant * self.config['seuil_facteur']
        except Exception as e:
            print(f"Erreur calibration: {e}")

    def callback(self, indata, frames, time_info, status):
        if not self.running: return
        maintenant = time.time()
        niveau = np.sqrt(np.mean(indata**2))
        
        if self.socketio and random.random() < 0.15:
            self.socketio.emit('volume', {'level': float(niveau), 'seuil': float(self.seuil)})

        if maintenant < self.temps_fin_lecture: return

        if niveau > self.seuil and (maintenant - self.dernier_declenchement) > self.config['delai_anti_rebond']:
            self.dernier_declenchement = maintenant
            
            # Récupérer les sons du pack actif
            active_pack = self.config.get('pack_actif', 'Tous')
            sons_disponibles = self.packs.get(active_pack, self.packs["Tous"])
            
            if not sons_disponibles: return

            if not self.playlist:
                self.playlist = list(sons_disponibles)
                random.shuffle(self.playlist)
            
            son = self.playlist.pop(0)
            data = son['data'].copy()
            sr = son['sr']
            
            if self.config.get('troll_mode'):
                data *= random.uniform(0.6, 2.0)
                sr = int(sr * random.uniform(0.8, 1.2))
            
            self.temps_fin_lecture = maintenant + (len(data) / sr)
            sd.play(data, samplerate=sr)
            
            if self.socketio:
                self.socketio.emit('detection', {'nom': son['nom'], 'pack': son['pack'], 'niveau': float(niveau)})

    def run(self):
        self.scan_packs()
        self.calibrate()
        self.running = True
        try:
            with sd.InputStream(callback=self.callback, channels=1, samplerate=44100, blocksize=4410):
                while self.running:
                    sd.sleep(100)
        except Exception as e:
            print(f"Erreur flux audio: {e}")

engine = AudioEngine()

# --- SERVEUR WEB ---
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='gevent')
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
        engine.playlist = [] # Reset playlist on config change
        return jsonify({"status": "ok"})
    return jsonify(engine.config)

@app.route('/api/packs', methods=['GET'])
def list_packs():
    return jsonify(list(engine.packs.keys()))

@app.route('/api/calibrate', methods=['POST'])
def api_calibrate():
    threading.Thread(target=engine.calibrate, daemon=True).start()
    return jsonify({"status": "started"})

@app.route('/api/reload', methods=['POST'])
def api_reload():
    engine.scan_packs()
    return jsonify({"packs": list(engine.packs.keys())})

if __name__ == '__main__':
    threading.Thread(target=engine.run, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
