import os
import requests
import re
from bs4 import BeautifulSoup
from werkzeug.utils import secure_filename

def download_pack(keyword, pack_name, count=10):
    url = f"https://www.myinstants.com/fr/search/?name={keyword.replace(' ', '+')}"
    print(f"Scraping {keyword} pour le pack {pack_name}...")
    
    headers = {'User-Agent': 'Mozilla/5.0'}
    r = requests.get(url, headers=headers)
    soup = BeautifulSoup(r.text, 'html.parser')
    
    # Trouver les boutons de son
    buttons = soup.find_all('div', class_='instant')
    
    dest_dir = f"sons/{pack_name}"
    if not os.path.exists(dest_dir): os.makedirs(dest_dir)
    
    downloaded = 0
    for btn in buttons:
        if downloaded >= count: break
        
        # Le nom du son
        name_tag = btn.find('a', class_='instant-link')
        if not name_tag: continue
        name = name_tag.text.strip()
        
        # Le lien MP3 (souvent dans onmouseenter)
        btn_div = btn.find('div', class_='small-button')
        if not btn_div: continue
        
        match = re.search(r"play\('(.+?)'\)", btn_div.get('onmouseenter', ''))
        if not match: continue
        
        mp3_url = "https://www.myinstants.com" + match.group(1)
        
        filename = secure_filename(name) + ".mp3"
        path = os.path.join(dest_dir, filename)
        
        try:
            print(f"  -> Téléchargement: {name}...")
            mp3_data = requests.get(mp3_url, headers=headers).content
            with open(path, 'wb') as f:
                f.write(mp3_data)
            downloaded += 1
        except Exception as e:
            print(f"  !! Erreur {name}: {e}")

    print(f"Pack {pack_name} terminé ({downloaded} sons).\n")

# Création des packs
download_pack("france trending", "France_Trending")
download_pack("meme 2026", "Memes_2026")
