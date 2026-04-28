# PC Touch Sound 🔊 Studio Edition

Un programme Python ultra-moderne qui transforme votre PC en un instrument de troll ou de soundboard réactif aux chocs physiques.

## 🚀 Fonctionnalités "Studio Edition"

- **Dashboard Web Premium** : Interface moderne (Glassmorphism) pour visualiser le son en temps réel via WebSockets.
- **Gestion par Packs (Albums)** : Organisez vos sons dans des sous-dossiers (ex: `sons/Anime`, `sons/Memes_FR`). Sélectionnez votre pack actif depuis l'interface.
- **Troll Mode** : Activez le mode chaos pour des variations aléatoires de volume et de pitch à chaque tape.
- **Importateur MyInstants** : Recherchez et téléchargez des sons directement depuis le tableau de bord.
- **Stealth Mode** : Rendez l'interface presque invisible pour une utilisation discrète.
- **Docker Ready** : Prêt à être déployé dans un conteneur pour une portabilité maximale.

## 🛠 Installation Rapide

1. **Environnement** :
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

2. **Dépendances** :
   ```bash
   pip install sounddevice numpy soundfile flask flask-socketio gevent gevent-websocket requests
   ```

3. **Lancement** :
   ```bash
   python app.py
   ```

4. **Accès** : Ouvrez [http://localhost:5001](http://localhost:5001)

## 📁 Structure des dossiers
- `app.py` : Le cerveau du projet (Audio + Web).
- `sons/` : Votre bibliothèque audio. Créez des sous-dossiers pour créer de nouveaux "Packs".
- `templates/` : L'interface utilisateur.
- `config.json` : Vos réglages sauvegardés.

---
Développé avec ❤️ par Antigravity.
