# 🗺️ Feuille de Route (Roadmap) - Pc-touch-sound

Ce document détaille les futures fonctionnalités prévues pour l'amélioration continue du projet "Studio Edition". Le développement de ces fonctionnalités est organisé en branches distinctes pour un flux de travail Git propre.

## 📦 1. Packaging et Distribution (Branche : `feature/packaging-standalone`)
*   **Objectif :** Rendre le projet facilement distribuable à des amis sans nécessiter l'installation de Python.
*   **Tâches :**
    *   Configuration de `PyInstaller` ou `auto-py-to-exe`.
    *   Création de scripts de build automatiques pour Windows (`.exe`) et macOS (`.app`).
    *   Ajout d'une icône système (Tray Icon) via `pystray` pour tourner en arrière-plan sans terminal.

## 🎤 2. Routage Audio Virtuel (Branche : `feature/virtual-audio-routing`)
*   **Objectif :** Permettre au son d'être diffusé dans des appels vocaux (Discord, Zoom) au lieu des simples haut-parleurs.
*   **Tâches :**
    *   Intégration du routage vers "VB-Audio Cable" ou "BlackHole".
    *   Option dans l'interface pour basculer entre la sortie "Haut-parleurs" et la sortie "Câble Virtuel".
    *   Gestion du monitoring (entendre le son soi-même pendant qu'il part dans le micro).

## 🧠 3. Détection Intelligente par IA (Branche : `feature/ml-smart-detection`)
*   **Objectif :** Éviter les faux positifs (comme la voix) et ne déclencher les sons que lors de véritables chocs/tapes sur le bureau.
*   **Tâches :**
    *   Remplacement du seuil RMS basique par un modèle de Machine Learning léger (ex: SVM ou réseau de neurones avec TensorFlow Lite).
    *   Entraînement du modèle sur des échantillons de "chocs physiques" vs "bruit ambiant/voix".

## ⌨️ 4. Contrôle Hybride et Macros (Branche : `feature/hybrid-hotkeys`)
*   **Objectif :** Ajouter la possibilité de déclencher des sons spécifiques via des touches du clavier ou des appareils externes.
*   **Tâches :**
    *   Intégration de la librairie `keyboard` ou `pynput`.
    *   Interface UI pour assigner un raccourci clavier à un son ou un pack spécifique.
    *   (Optionnel) Création d'une API REST locale pour s'interfacer avec un Elgato Stream Deck.

## 📊 5. Base de Données & Gamification (Branche : `feature/sqlite-gamification`)
*   **Objectif :** Rendre l'utilisation plus ludique et conserver un historique avancé.
*   **Tâches :**
    *   Migration des données de `config.json` vers une base de données `SQLite`.
    *   Suivi des statistiques : son le plus joué, meilleur combo, temps total d'utilisation.
    *   Création d'un système de "Succès" (Achievements) déblocables dans l'interface (ex: "Tape-dur : Atteindre un combo de 50").
