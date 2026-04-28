import sounddevice as sd
import numpy as np
import soundfile as sf
import os
import random
import time
import threading
import json
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit

# --- CONFIGURATION INITIALE ---
CONFIG_FILE = 'config.json'
DEFAULT_CONFIG = {
    "dossier_sons": "./sons",
    "seuil_facteur": 15.0,
    "duree_ecoute": 0.1,
    "freq_echantillonnage": 44100,
    "delai_anti_rebond": 1.5,
    "duree_max_son": 2.0,
    "troll_mode": False
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return {**DEFAULT_CONFIG, **json.load(f)}
    return DEFAULT_CONFIG

def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=4)

config = load_config()

# --- MOTEUR AUDIO ---
class AudioEngine:
    def __init__(self, config):
        self.config = config
        self.running = False
        self.sons_charges = []
        self.playlist = []
        self.temps_fin_lecture = 0
        self.dernier_declenchement = 0
        self.bruit_ambiant = 0.001
        self.seuil = 0.01
        self.dernier_niveau = 0
        self.socketio = None

    def load_sounds(self):
        self.sons_charges = []
        dossier = self.config['dossier_sons']
        if not os.path.exists(dossier):
            os.makedirs(dossier)
        
        for f in os.listdir(dossier):
            if f.lower().endswith(('.wav', '.mp3', '.ogg', '.flac')):
                chemin = os.path.join(dossier, f)
                try:
                    data, sr = sf.read(chemin)
                    duree_max = self.config['duree_max_son']
                    if len(data) / sr > duree_max:
                        data = data[:int(duree_max * sr)]
                    self.sons_charges.append({'nom': f, 'data': data, 'sr': sr})
                except Exception as e:
                    print(f"Erreur chargement {f}: {e}")
        self.playlist = []

    def calibrate(self):
        fs = self.config['freq_echantillonnage']
        print("Calibration...")
        rec = sd.rec(int(2 * fs), samplerate=fs, channels=1, dtype='float32')
        sd.wait()
        self.bruit_ambiant = np.sqrt(np.mean(rec**2))
        self.seuil = self.bruit_ambiant * self.config['seuil_facteur']
        print(f"Calibration finie. Seuil: {self.seuil:.5f}")

    def audio_callback(self, indata, frames, time_info, status):
        if not self.running: return
        
        maintenant = time.time()
        self.dernier_niveau = np.sqrt(np.mean(indata**2))
        
        # Envoyer le niveau en temps réel au WebUI (limité pour perf)
        if self.socketio and random.random() < 0.3:
            self.socketio.emit('volume', {'level': float(self.dernier_niveau), 'seuil': float(self.seuil)})

        if maintenant < self.temps_fin_lecture:
            return

        if self.dernier_niveau > self.seuil and (maintenant - self.dernier_declenchement) > self.config['delai_anti_rebond']:
            self.dernier_declenchement = maintenant
            if not self.sons_charges: return

            if not self.playlist:
                self.playlist = list(self.sons_charges)
                random.shuffle(self.playlist)
            
            son = self.playlist.pop(0)
            
            data = son['data'].copy()
            sr = son['sr']
            
            # JUICE: Troll Mode Effects
            if self.config.get('troll_mode'):
                # Random volume (entre 50% et 200%)
                data *= random.uniform(0.5, 2.0)
                # Pitch shift aléatoire (changeant le sample rate)
                sr = int(sr * random.uniform(0.8, 1.2))
            
            self.temps_fin_lecture = maintenant + (len(data) / sr)
            sd.play(data, samplerate=sr)
            
            if self.socketio:
                self.socketio.emit('detection', {'nom': son['nom'], 'niveau': float(self.dernier_niveau)})

    def run(self):
        self.load_sounds()
        self.calibrate()
        self.running = True
        fs = self.config['freq_echantillonnage']
        block = int(self.config['duree_ecoute'] * fs)
        
        with sd.InputStream(callback=self.audio_callback, channels=1, samplerate=fs, blocksize=block):
            while self.running:
                sd.sleep(100)

engine = AudioEngine(config)

# --- SERVEUR WEB ---
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")
engine.socketio = socketio

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/config', methods=['GET', 'POST'])
def handle_config():
    if request.method == 'POST':
        new_config = request.json
        config.update(new_config)
        save_config(config)
        engine.config = config
        engine.seuil = engine.bruit_ambiant * config['seuil_facteur']
        return jsonify({"status": "ok"})
    return jsonify(config)

@app.route('/api/calibrate', methods=['POST'])
def run_calibrate():
    threading.Thread(target=engine.calibrate).start()
    return jsonify({"status": "calibrating"})

@app.route('/api/reload', methods=['POST'])
def run_reload():
    engine.load_sounds()
    return jsonify({"count": len(engine.sons_charges)})

def start_audio():
    engine.run()

if __name__ == '__main__':
    threading.Thread(target=start_audio, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
