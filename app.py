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
    "delai_anti_rebond": 1.5,
    "duree_max_son": 2.0,
    "troll_mode": False,
    "pack_actif": "Tous",
    "device_index": None  # Auto-select si None
}

# --- GESTIONNAIRE DE CONFIGURATION ---
class ConfigManager:
    @staticmethod
    def load() -> Dict[str, Any]:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    return {**DEFAULT_CONFIG, **json.load(f)}
            except Exception as e:
                logger.error(f"Erreur chargement config: {e}")
        return DEFAULT_CONFIG.copy()

    @staticmethod
    def save(config: Dict[str, Any]):
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(config, f, indent=4)
        except Exception as e:
            logger.error(f"Erreur sauvegarde config: {e}")

# --- MOTEUR AUDIO ROBUSTE ---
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

    def get_devices(self) -> List[Dict]:
        """Liste les périphériques d'entrée disponibles."""
        try:
            devices = sd.query_devices()
            inputs = []
            for i, d in enumerate(devices):
                if d['max_input_channels'] > 0:
                    inputs.append({"index": i, "name": d['name'], "default": i == sd.default.device[0]})
            return inputs
        except Exception as e:
            logger.error(f"Erreur listing périphériques: {e}")
            return []

    def scan_packs(self):
        """Scanne récursivement le dossier sons pour créer des albums."""
        logger.info("Scanning des packs de sons...")
        new_packs = {"Tous": []}
        if not os.path.exists(SONS_DIR): os.makedirs(SONS_DIR)
        
        for root, _, files in os.walk(SONS_DIR):
            rel_path = os.path.relpath(root, SONS_DIR)
            pack_name = "Racine" if rel_path == "." else rel_path
            
            if pack_name not in new_packs:
                new_packs[pack_name] = []
                
            for f in files:
                if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                    try:
                        data, sr = sf.read(os.path.join(root, f))
                        # Normalisation & Tronquage
                        if len(data.shape) > 1: data = data[:, 0] # Mono
                        duree_max = self.config['duree_max_son']
                        if len(data) / sr > duree_max:
                            data = data[:int(duree_max * sr)]
                        
                        son_obj = {'nom': f, 'data': data, 'sr': sr, 'pack': pack_name}
                        new_packs[pack_name].append(son_obj)
                        new_packs["Tous"].append(son_obj)
                    except Exception as e:
                        logger.warning(f"Fichier corrompu ou illisible {f}: {e}")
        
        self.packs = new_packs
        self.playlist = []
        logger.info(f"Scan terminé: {len(self.packs)} packs trouvés.")

    def calibrate(self, duration: float = 1.5):
        """Mesure le bruit ambiant pour ajuster le seuil."""
        logger.info("Calibration en cours...")
        try:
            fs = 44100
            rec = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32', device=self.config.get('device_index'))
            sd.wait()
            self.bruit_ambiant = np.sqrt(np.mean(rec**2))
            self.seuil = self.bruit_ambiant * self.config['seuil_facteur']
            logger.info(f"Calibration finie. Seuil réglé à: {self.seuil:.6f}")
        except Exception as e:
            logger.error(f"Échec calibration: {e}")

    def _audio_callback(self, indata, frames, time_info, status):
        """Callback de traitement en temps réel."""
        if status: logger.warning(f"Audio Status: {status}")
        if not self.running: return
        
        maintenant = time.time()
        niveau = np.sqrt(np.mean(indata**2))
        
        # Envoi visuel limité pour économiser le CPU/Réseau
        if maintenant % 0.1 < 0.02: 
            self.socketio.emit('volume', {'level': float(niveau), 'seuil': float(self.seuil)})

        if maintenant < self.temps_fin_lecture: return

        if niveau > self.seuil and (maintenant - self.dernier_declenchement) > self.config['delai_anti_rebond']:
            self._trigger_sound(niveau, maintenant)

    def _trigger_sound(self, niveau: float, maintenant: float):
        self.dernier_declenchement = maintenant
        active_pack = self.config.get('pack_actif', 'Tous')
        sons = self.packs.get(active_pack, self.packs["Tous"])
        
        if not sons: return

        if not self.playlist:
            self.playlist = list(sons)
            random.shuffle(self.playlist)
        
        son = self.playlist.pop(0)
        data, sr = son['data'].copy(), son['sr']
        
        # Effets Troll
        if self.config.get('troll_mode'):
            data *= random.uniform(0.5, 2.2)
            sr = int(sr * random.uniform(0.8, 1.25))
        
        self.temps_fin_lecture = maintenant + (len(data) / sr)
        try:
            sd.play(data, samplerate=sr, device=self.config.get('device_index'))
            self.socketio.emit('detection', {'nom': son['nom'], 'pack': son['pack'], 'niveau': float(niveau)})
        except Exception as e:
            logger.error(f"Erreur lecture {son['nom']}: {e}")

    def stop(self):
        self.running = False
        if self.stream:
            self.stream.stop()
            self.stream.close()

    def run(self):
        self.scan_packs()
        self.calibrate()
        self.running = True
        
        try:
            device = self.config.get('device_index')
            with sd.InputStream(callback=self._audio_callback, channels=1, samplerate=44100, 
                                blocksize=2048, device=device) as self.stream:
                logger.info(f"Moteur audio démarré sur périphérique index {device}")
                while self.running:
                    sd.sleep(100)
        except Exception as e:
            logger.critical(f"Erreur fatale moteur audio: {e}")
            self.socketio.emit('error', {'message': "Impossible d'accéder au microphone."})

# --- APPLICATION WEB ---
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='gevent')
engine = AudioEngine(socketio)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/config', methods=['GET', 'POST'])
def api_config():
    if request.method == 'POST':
        new_config = request.json
        engine.config.update(new_config)
        ConfigManager.save(engine.config)
        engine.seuil = engine.bruit_ambiant * engine.config['seuil_facteur']
        # Si le device change, on redémarre le moteur (dans une vraie app pro)
        return jsonify({"status": "ok"})
    return jsonify(engine.config)

@app.route('/api/devices', methods=['GET'])
def api_devices():
    return jsonify(engine.get_devices())

@app.route('/api/packs', methods=['GET'])
def api_packs():
    return jsonify(list(engine.packs.keys()))

@app.route('/api/calibrate', methods=['POST'])
def api_calibrate():
    threading.Thread(target=engine.calibrate, daemon=True).start()
    return jsonify({"status": "started"})

if __name__ == '__main__':
    threading.Thread(target=engine.run, daemon=True).start()
    logger.info("Serveur Dashboard démarré sur http://localhost:5001")
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
