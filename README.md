# PC Touch Sound

Un programme Python qui surveille le microphone de votre PC et déclenche un son dès qu'un choc ou une tape est détecté sur le boîtier.

## Fonctionnalités
- Détection de pics sonores (chocs/tapes) via le microphone.
- Calibration automatique du bruit ambiant au démarrage.
- Playlist intelligente (mélange aléatoire) : tous les sons sont joués avant de recommencer un cycle.
- Tronquage automatique des sons trop longs (max 2 secondes).
- Ignore le microphone pendant la lecture pour éviter les boucles infinies.
- Chargement des sons en mémoire pour une réactivité instantanée.

## Installation

1. Clonez ce dépôt.
2. Créez un environnement virtuel :
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Installez les dépendances :
   ```bash
   pip install sounddevice numpy soundfile
   ```

## Utilisation

1. Placez vos fichiers audio (.wav, .mp3) dans le dossier `sons/`.
2. Lancez le script :
   ```bash
   python tap_sounds.py
   ```
3. Tapotez légèrement votre PC pour déclencher les sons !
