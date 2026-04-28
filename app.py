import os
import sys
import time
import json
import random
import logging
import threading
import requests
import re
import numpy as np
import sounddevice as sd
import soundfile as sf
from typing import Dict, List, Optional, Any
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO
from werkzeug.utils import secure_filename
from bs4 import BeautifulSoup

# --- LOGGING ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

# --- CONFIG & PATHS ---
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
    "auto_grow": True,
    "downloaded_slugs": []
}

class ConfigManager:
    @staticmethod
    def load():
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r') as f:
                    return {**DEFAULT_CONFIG, **json.load(f)}
            except: return DEFAULT_CONFIG.copy()
        return DEFAULT_CONFIG.copy()
    @staticmethod
    def save(config):
        try:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(config, f, indent=4)
        except: pass

# --- AUDIO ENGINE WITH AUTO-GROW ---
class AudioEngine:
    def __init__(self, socketio: SocketIO):
        self.config = ConfigManager.load()
        self.socketio = socketio
        self.running = False
        self.packs = {"Tous": []}
        self.playlist = []
        self.temps_fin_lecture = 0.0
        self.dernier_declenchement = 0.0
        self.bruit_ambiant = 0.0001
        self.seuil = 0.001
        self.stream = None
        self.stats = {"taps": 0, "combo": 0, "last_tap": 0}

    def scan_packs(self):
        logger.info("Scanning bibliothèque...")
        new_packs = {"Tous": []}
        if not os.path.exists(SONS_DIR): os.makedirs(SONS_DIR)
        
        ignored = self.config.get('ignored_sounds', [])
        for root, _, files in os.walk(SONS_DIR):
            rel = os.path.relpath(root, SONS_DIR)
            pack = "Racine" if rel == "." else rel
            if pack not in new_packs: new_packs[pack] = []
            for f in files:
                if f in ignored: continue
                if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                    path = os.path.join(root, f)
                    try:
                        # Vérifier si le fichier est lisible avant de charger
                        info = sf.info(path)
                        if info.duration > 0:
                            data, sr = sf.read(path)
                            if len(data.shape) > 1: data = data[:, 0]
                            
                            # Limiter la durée
                            duree_max = self.config.get('duree_max_son', 10.0)
                            if info.duration > duree_max:
                                data = data[:int(duree_max * sr)]
                                
                            son = {'nom': f, 'data': data, 'sr': sr, 'pack': pack}
                            new_packs[pack].append(son)
                            new_packs["Tous"].append(son)
                    except Exception as e:
                        logger.debug(f"Fichier {f} illisible: {e}")
        self.packs = new_packs
        self.playlist = []
        logger.info(f"Scan terminé. {len(self.packs['Tous'])} sons chargés.")

    def grow_library(self):
        """Télécharge 3-4 nouveaux sons tendances pour renouveler la bibliothèque."""
        if not self.config.get('auto_grow'): return
        logger.info("Auto-Grow: Recherche de nouveaux sons...")
        try:
            headers = {'User-Agent': 'Mozilla/5.0'}
            r = requests.get("https://www.myinstants.com/fr/trending/", headers=headers, timeout=10)
            soup = BeautifulSoup(r.text, 'html.parser')
            instants = soup.find_all('div', class_='instant')
            
            downloaded_count = 0
            history = self.config.get('downloaded_slugs', [])
            
            # Destination par défaut
            dest = os.path.join(SONS_DIR, "Nouveautés")
            if not os.path.exists(dest): os.makedirs(dest)
            
            for inst in instants:
                if downloaded_count >= 4: break
                
                link = inst.find('a', class_='instant-link')
                btn_div = inst.find('div', class_='small-button')
                if not link or not btn_div: continue
                
                # Extraire l'URL MP3 exacte depuis l'attribut onmouseenter
                match = re.search(r"play\('(.+?)'\)", btn_div.get('onmouseenter', ''))
                if not match: continue
                
                mp3_url = "https://www.myinstants.com" + match.group(1)
                slug = mp3_url.split('/')[-1].replace('.mp3', '')
                
                if slug in history: continue
                
                try:
                    r_mp3 = requests.get(mp3_url, headers=headers, timeout=5)
                    if r_mp3.status_code == 200 and len(r_mp3.content) > 2000:
                        filename = secure_filename(link.text.strip()) + ".mp3"
                        with open(os.path.join(dest, filename), 'wb') as f:
                            f.write(r_mp3.content)
                        
                        history.append(slug)
                        downloaded_count += 1
                        logger.info(f"Auto-Grow: Ajouté '{link.text.strip()}' ({slug})")
                    else:
                        logger.warning(f"Auto-Grow: Échec téléchargement pour {slug}")
                except Exception as e:
                    logger.debug(f"Erreur téléchargement {slug}: {e}")
                    continue
                
            if downloaded_count > 0:
                self.config['downloaded_slugs'] = history
                ConfigManager.save(self.config)
                self.scan_packs()
                self.socketio.emit('status', {'message': f"{downloaded_count} nouveaux sons ajoutés !"})
        except Exception as e:
            logger.error(f"Auto-Grow échoué: {e}")

    def _audio_callback(self, indata, frames, time_info, status):
        if not self.running: return
        now = time.time()
        lvl = np.sqrt(np.mean(indata**2))
        
        if now % 0.1 < 0.02: 
            self.socketio.emit('volume', {'level': float(lvl), 'seuil': float(self.seuil)})
        
        if now < self.temps_fin_lecture: return

        if lvl > self.seuil and (now - self.dernier_declenchement) > self.config['delai_anti_rebond']:
            self._trigger(lvl, now)

    def _trigger(self, lvl, now):
        self.dernier_declenchement = now
        self.stats['taps'] += 1
        if now - self.stats['last_tap'] < 2.0: self.stats['combo'] += 1
        else: self.stats['combo'] = 1
        self.stats['last_tap'] = now

        active = self.config.get('pack_actif', 'Tous')
        sons = self.packs.get(active, self.packs["Tous"])
        if not sons: return

        if not self.playlist:
            self.playlist = list(sons)
            random.shuffle(self.playlist)
        
        son = self.playlist.pop(0)
        data, sr = son['data'].copy(), son['sr']
        data *= self.config.get('master_gain', 1.0)
        
        if self.config.get('troll_mode'):
            data *= random.uniform(0.6, 2.4)
            sr = int(sr * random.uniform(0.7, 1.3))
            
        self.temps_fin_lecture = now + (len(data) / sr)
        try:
            sd.play(data, samplerate=sr, device=self.config.get('device_index'))
            self.socketio.emit('detection', {
                'nom': son['nom'], 'pack': son['pack'], 
                'combo': self.stats['combo'], 'total_taps': self.stats['taps']
            })
        except: pass

    def run(self):
        self.scan_packs()
        # Lancement de l'auto-grow en arrière-plan
        threading.Thread(target=self.grow_library, daemon=True).start()
        
        try:
            fs = 44100
            rec = sd.rec(int(1.0 * fs), samplerate=fs, channels=1, dtype='float32', device=self.config.get('device_index'))
            sd.wait()
            self.bruit_ambiant = np.sqrt(np.mean(rec**2))
            self.seuil = self.bruit_ambiant * self.config['seuil_facteur']
            
            self.running = True
            with sd.InputStream(callback=self._audio_callback, channels=1, samplerate=fs, blocksize=2048, device=self.config.get('device_index')):
                while self.running: sd.sleep(100)
        except: self.socketio.emit('error', {'message': "Erreur Micro"})

# --- APP ---
app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='gevent')
engine = AudioEngine(socketio)

@app.route('/')
def index(): return render_template('index.html')

@app.route('/api/config', methods=['GET', 'POST'])
def api_config():
    if request.method == 'POST':
        engine.config.update(request.json)
        ConfigManager.save(engine.config)
        engine.seuil = engine.bruit_ambiant * engine.config['seuil_facteur']
        return jsonify({"status": "ok"})
    return jsonify(engine.config)

@app.route('/api/sounds/all', methods=['GET'])
def api_all_sounds():
    all_f = []
    for root, _, files in os.walk(SONS_DIR):
        rel = os.path.relpath(root, SONS_DIR)
        pack = "Racine" if rel == "." else rel
        for f in files:
            if '.' in f and f.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS:
                all_f.append({"nom": f, "pack": pack, "enabled": f not in engine.config['ignored_sounds']})
    return jsonify(all_f)

@app.route('/api/devices', methods=['GET'])
def api_devices():
    try:
        devs = sd.query_devices()
        return jsonify([{"index": i, "name": d['name']} for i, d in enumerate(devs) if d['max_input_channels'] > 0])
    except: return jsonify([])

@app.route('/api/packs', methods=['GET'])
def api_packs(): return jsonify(list(engine.packs.keys()))

@app.route('/api/calibrate', methods=['POST'])
def api_calibrate():
    threading.Thread(target=engine.run, daemon=True).start() # Restart/Calibrate
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    threading.Thread(target=engine.run, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
