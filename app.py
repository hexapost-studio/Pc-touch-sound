import os
import sys
import time
import json
import random
import logging
import threading
import numpy as np
import sounddevice as sd
import soundfile as sf
import requests
from typing import Dict, List, Optional, Any
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
from werkzeug.utils import secure_filename

# --- CONFIGURATION LOGGING ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

# --- CONSTANTES & CHEMINS ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SONS_DIR = os.path.join(BASE_DIR, 'sons')
CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')
ALLOWED_EXTENSIONS = {'wav', 'mp3', 'ogg', 'flac'}

DEFAULT_CONFIG = {
    "seuil_facteur": 15.0,
    "delai_anti_rebond": 0.8,
    "duree_max_son": 10.0,
    "master_gain": 1.0,
    "troll_mode": False,
    "pack_actif": "Tous",
    "device_index": None,
    "ignored_sounds": [],
    "ignored_packs": []
}

class ConfigManager:
    @staticmethod
    def load() -> Dict[str, Any]:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    return {**DEFAULT_CONFIG, **json.load(f)}
            except: return DEFAULT_CONFIG.copy()
        return DEFAULT_CONFIG.copy()

    @staticmethod
    def save(config: Dict[str, Any]):
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(config, f, indent=4)
        except: pass

# --- MOTEUR AUDIO AVANCÉ ---
class AudioEngine:
    def __init__(self, socketio: SocketIO):
        self.config = ConfigManager.load()
        self.socketio = socketio
        self.running = False
        self.packs: Dict[str, List[Dict]] = {"Tous": []}
        self.playlist: List[Dict] = []
        self.temps_fin_lecture = 0.0
        self.dernier_declenchement = 0.0
        self.bruit_ambiant = 0.0001
        self.seuil = 0.001
        self.stream: Optional[sd.InputStream] = None
        self.stats = {"taps": 0, "combo": 0, "last_tap": 0}

    def scan_packs(self):
        logger.info("Mise à jour de la bibliothèque audio...")
        new_packs = {"Tous": []}
        if not os.path.exists(SONS_DIR): os.makedirs(SONS_DIR)
        
        ignored_sounds = self.config.get('ignored_sounds', [])
        ignored_packs = self.config.get('ignored_packs', [])

        for root, _, files in os.walk(SONS_DIR):
            rel_path = os.path.relpath(root, SONS_DIR)
            pack_name = "Racine" if rel_path == "." else rel_path
            
            if pack_name in ignored_packs: continue
            if pack_name not in new_packs: new_packs[pack_name] = []
                
            for f in files:
                if f in ignored_sounds: continue
                if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                    try:
                        data, sr = sf.read(os.path.join(root, f))
                        if len(data.shape) > 1: data = data[:, 0]
                        
                        duree_max = self.config['duree_max_son']
                        if len(data) / sr > duree_max:
                            data = data[:int(duree_max * sr)]
                        
                        son_obj = {'nom': f, 'data': data, 'sr': sr, 'pack': pack_name}
                        new_packs[pack_name].append(son_obj)
                        new_packs["Tous"].append(son_obj)
                    except: pass
        
        self.packs = new_packs
        self.playlist = []

    def calibrate(self):
        try:
            fs = 44100
            rec = sd.rec(int(1.0 * fs), samplerate=fs, channels=1, dtype='float32', device=self.config.get('device_index'))
            sd.wait()
            self.bruit_ambiant = np.sqrt(np.mean(rec**2))
            self.seuil = self.bruit_ambiant * self.config['seuil_facteur']
        except: pass

    def _audio_callback(self, indata, frames, time_info, status):
        if not self.running: return
        maintenant = time.time()
        niveau = np.sqrt(np.mean(indata**2))
        
        if maintenant % 0.1 < 0.02: 
            self.socketio.emit('volume', {'level': float(niveau), 'seuil': float(self.seuil)})

        if maintenant < self.temps_fin_lecture: return

        if niveau > self.seuil and (maintenant - self.dernier_declenchement) > self.config['delai_anti_rebond']:
            self._trigger_sound(niveau, maintenant)

    def _trigger_sound(self, niveau: float, maintenant: float):
        self.dernier_declenchement = maintenant
        
        # Gestion Combo (Juice)
        if maintenant - self.stats['last_tap'] < 2.0:
            self.stats['combo'] += 1
        else:
            self.stats['combo'] = 1
        self.stats['taps'] += 1
        self.stats['last_tap'] = maintenant

        active_pack = self.config.get('pack_actif', 'Tous')
        sons = self.packs.get(active_pack, self.packs["Tous"])
        if not sons: return

        if not self.playlist:
            self.playlist = list(sons)
            random.shuffle(self.playlist)
        
        son = self.playlist.pop(0)
        data, sr = son['data'].copy(), son['sr']
        
        # Application du Gain & Effets
        data *= self.config.get('master_gain', 1.0)
        if self.config.get('troll_mode'):
            data *= random.uniform(0.6, 2.5)
            sr = int(sr * random.uniform(0.7, 1.3))
        
        self.temps_fin_lecture = maintenant + (len(data) / sr)
        try:
            sd.play(data, samplerate=sr, device=self.config.get('device_index'))
            self.socketio.emit('detection', {
                'nom': son['nom'], 
                'pack': son['pack'], 
                'niveau': float(niveau),
                'combo': self.stats['combo'],
                'total_taps': self.stats['taps']
            })
        except: pass

    def run(self):
        self.scan_packs()
        self.calibrate()
        self.running = True
        try:
            device = self.config.get('device_index')
            with sd.InputStream(callback=self._audio_callback, channels=1, samplerate=44100, blocksize=2048, device=device):
                while self.running: sd.sleep(100)
        except: self.socketio.emit('error', {'message': "Erreur Micro"})

engine = AudioEngine(None)

# --- APP FLASK ---
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='gevent')
engine.socketio = socketio

@app.route('/')
def index(): return render_template('index.html')

@app.route('/api/config', methods=['GET', 'POST'])
def api_config():
    if request.method == 'POST':
        engine.config.update(request.json)
        ConfigManager.save(engine.config)
        engine.seuil = engine.bruit_ambiant * engine.config['seuil_facteur']
        engine.scan_packs() # Re-scan pour prendre en compte les sons ignorés
        return jsonify({"status": "ok"})
    return jsonify(engine.config)

@app.route('/api/sounds/all', methods=['GET'])
def api_all_sounds():
    all_files = []
    for root, _, files in os.walk(SONS_DIR):
        rel_path = os.path.relpath(root, SONS_DIR)
        pack = "Racine" if rel_path == "." else rel_path
        for f in files:
            if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                all_files.append({"nom": f, "pack": pack, "enabled": f not in engine.config['ignored_sounds']})
    return jsonify(all_files)

@app.route('/api/devices', methods=['GET'])
def api_devices(): return jsonify(engine.get_devices())

@app.route('/api/packs', methods=['GET'])
def api_packs(): return jsonify(list(engine.packs.keys()))

@app.route('/api/calibrate', methods=['POST'])
def api_calibrate():
    threading.Thread(target=engine.calibrate, daemon=True).start()
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    threading.Thread(target=engine.run, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
