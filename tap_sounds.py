import sounddevice as sd
import numpy as np
import soundfile as sf
import os
import random
import time

# ------------------ CONFIGURATION ------------------
DOSSIER_SONS = "./sons"          # dossier contenant vos fichiers audio (.wav, .mp3, .ogg...)
SEUIL_FACTEUR = 15.0            # sensibilité : plus c'est haut, MOINS c'est sensible
DUREE_ECOUTE = 0.1              # durée de chaque échantillon analysé (en secondes)
FREQ_ECHANTILLONNAGE = 44100    # fréquence d'échantillonnage du micro
DELAI_ANTI_REBOND = 1.5         # secondes minimales entre deux déclenchements
DUREE_MAX_SON = 2.0             # tronquer les sons s'ils dépassent cette durée (secondes)
# ---------------------------------------------------

# Charger tous les sons en mémoire pour plus de réactivité
sons_charges = []
print(f"Chargement des sons depuis '{DOSSIER_SONS}'...")

for f in os.listdir(DOSSIER_SONS):
    if f.lower().endswith(('.wav', '.mp3', '.ogg', '.flac')):
        chemin = os.path.join(DOSSIER_SONS, f)
        try:
            data, sr = sf.read(chemin)
            # Tronquer si trop long
            if len(data) / sr > DUREE_MAX_SON:
                data = data[:int(DUREE_MAX_SON * sr)]
            sons_charges.append({'nom': f, 'data': data, 'sr': sr})
        except Exception as e:
            print(f"Erreur lors du chargement de {f} : {e}")

if not sons_charges:
    print(f"Erreur : aucun fichier audio valide trouvé dans '{DOSSIER_SONS}'")
    exit()

print(f"{len(sons_charges)} sons chargés et prêts.")

# Variables d'état
playlist = []
temps_fin_lecture = 0

# ---- Calibration rapide du bruit ambiant ----
print("Calibration du bruit ambiant (2 secondes, ne faites pas de bruit)...")
calibration = sd.rec(int(2 * FREQ_ECHANTILLONNAGE), samplerate=FREQ_ECHANTILLONNAGE, channels=1, dtype='float32')
sd.wait()
bruit_ambiant = np.sqrt(np.mean(calibration**2))
print(f"Niveau de bruit ambiant : {bruit_ambiant:.5f}")
seuil = bruit_ambiant * SEUIL_FACTEUR
print(f"Seuil de déclenchement : {seuil:.5f}")

# ---- Boucle d'écoute ----
dernier_declenchement = 0

def callback(indata, frames, time_info, status):
    global dernier_declenchement, playlist, temps_fin_lecture
    
    maintenant = time.time()
    
    # Si on est encore dans la durée du son précédent, on ignore le micro
    if maintenant < temps_fin_lecture:
        return
        
    if status:
        print(f"Status: {status}")
        
    # Calcul de l'énergie (RMS) de l'échantillon courant
    niveau = np.sqrt(np.mean(indata**2))

    if niveau > seuil and (maintenant - dernier_declenchement) > DELAI_ANTI_REBOND:
        print(f"Pic détecté ! (niveau={niveau:.5f})")
        dernier_declenchement = maintenant
        
        # Gérer la playlist pour jouer tous les sons sans répétition immédiate
        if not playlist:
            playlist = list(sons_charges)
            random.shuffle(playlist)
            # Optionnel : s'assurer que le premier son du nouveau cycle n'est pas le même
            # que le dernier du cycle précédent (si possible)
            
        son = playlist.pop(0)
        
        print(f"Lecture de : {son['nom']} ({len(playlist)} restants dans le cycle)")
        try:
            # On utilise les données pré-chargées (déjà tronquées si besoin)
            duree = len(son['data']) / son['sr']
            temps_fin_lecture = maintenant + duree
            
            sd.play(son['data'], samplerate=son['sr'])
        except Exception as e:
            print(f"Erreur de lecture : {e}")

print("Surveillance des tapes... Appuyez sur Ctrl+C pour arrêter.")
try:
    with sd.InputStream(callback=callback, channels=1, samplerate=FREQ_ECHANTILLONNAGE,
                       blocksize=int(DUREE_ECOUTE * FREQ_ECHANTILLONNAGE)):
        while True:
            sd.sleep(1000)
except KeyboardInterrupt:
    print("Arrêt demandé.")
