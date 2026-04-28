import os
import requests
from werkzeug.utils import secure_filename

def download_by_slugs(slugs, pack_name):
    dest_dir = f"sons/{pack_name}"
    if not os.path.exists(dest_dir): os.makedirs(dest_dir)
    print(f"Téléchargement du pack {pack_name}...")
    
    headers = {'User-Agent': 'Mozilla/5.0'}
    downloaded = 0
    
    for slug in slugs:
        # Nettoyage du nom pour le fichier
        name = slug.replace('-', ' ').title()
        filename = secure_filename(name) + ".mp3"
        path = os.path.join(dest_dir, filename)
        
        url = f"https://www.myinstants.com/media/sounds/{slug}.mp3"
        
        try:
            print(f"  -> {name}...")
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code == 200:
                with open(path, 'wb') as f:
                    f.write(r.content)
                downloaded += 1
            else:
                print(f"  !! Erreur {r.status_code} pour {slug}")
        except Exception as e:
            print(f"  !! Erreur {slug}: {e}")
            
    print(f"Pack {pack_name} terminé ({downloaded} sons).\n")

france_slugs = [
    "homer-ta-gueules", "jai-envie-de-te-cuireee-87229", "chuiiii-64224", 
    "cat-iphone-ringtone", "snapchat-message", "ouille-aie", 
    "le-chien-gims", "m-e-o-w", "lysopaine-ahh-entier", "1-000-000-000-iq"
]

meme_2026_slugs = [
    "for-sure-macron-82882", "hello-omfg-meme-2026-3901", "meme-sound-2026-viral-34471",
    "send-him-2-3-years-dagestan-and-forget-83740", "2026-meme-oi-a-u-88869",
    "the-last-67-15257", "cecil-what-are-you-gonna-do-74519", 
    "renato-cariani-rindo-meme-89153", "nethz-cuiudo-98990", "bazooka-bass-boosted-63013"
]

download_by_slugs(france_slugs, "France_Trending")
download_by_slugs(meme_2026_slugs, "Memes_2026")
