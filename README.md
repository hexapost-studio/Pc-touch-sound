# PC Touch Sound 🔊

Un programme Python ultra-moderne qui surveille le microphone de votre PC et déclenche un son dès qu'un choc ou une tape est détecté sur le boîtier.

## 🚀 Amélioration "Drastique" : Web Dashboard
Cette version inclut un tableau de bord complet accessible via votre navigateur.

- **Dashboard Web Premium** : Interface moderne (Glassmorphism) pour visualiser le son en temps réel.
- **Réglage Dynamique** : Ajustez la sensibilité et le délai sans redémarrer le script.
- **Calibration Live** : Relancez la calibration du bruit ambiant d'un simple clic.
- **Visualisation Graphique** : Graphique temps réel du niveau sonore et du seuil.
- **Playlist intelligente** : Mélange aléatoire garantissant que tous les sons sont joués.
- **Optimisé** : Chargement en mémoire et tronquage automatique (max 2s).

## 🛠 Installation

1. Clonez ce dépôt.
2. Créez un environnement virtuel :
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Installez les dépendances :
   ```bash
   pip install sounddevice numpy soundfile flask flask-socketio eventlet
   ```

## 🎮 Utilisation

1. Placez vos fichiers audio (.wav, .mp3) dans le dossier `sons/`.
2. Lancez le serveur :
   ```bash
   python app.py
   ```
3. Ouvrez votre navigateur sur **http://localhost:5001**.
4. Tapotez votre PC et admirez le résultat sur le dashboard !

---
Développé avec ❤️ par Antigravity.
