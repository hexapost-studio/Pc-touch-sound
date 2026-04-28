import os
import requests
from werkzeug.utils import secure_filename

sounds_2026 = [
  {"name": "For sure - Macron", "url": "https://www.myinstants.com/media/sounds/for-sure-macron.mp3"},
  {"name": "Hello omfg meme 2026", "url": "https://www.myinstants.com/media/sounds/hello-omfg-meme-2026.mp3"},
  {"name": "Meme Sound 2026 viral", "url": "https://www.myinstants.com/media/sounds/meme-sound-2026-viral.mp3"},
  {"name": "Send him 2-3 years dagestan and forget", "url": "https://www.myinstants.com/media/sounds/send-him-2-3-years-dagestan-and-forget.mp3"},
  {"name": "2026 meme oi a u", "url": "https://www.myinstants.com/media/sounds/2026-meme-oi-a-u.mp3"},
  {"name": "the last 67", "url": "https://www.myinstants.com/media/sounds/the-last-67.mp3"},
  {"name": "Cecil what are you gonna do", "url": "https://www.myinstants.com/media/sounds/cecil-what-are-you-gonna-do.mp3"},
  {"name": "Renato Cariani RINDO MEME", "url": "https://www.myinstants.com/media/sounds/renato-cariani-rindo-meme.mp3"},
  {"name": "NETHZ CUIUDO", "url": "https://www.myinstants.com/media/sounds/nethz-cuiudo.mp3"},
  {"name": "bazooka BASS BOOSTED", "url": "https://www.myinstants.com/media/sounds/bazooka-bass-boosted.mp3"}
]

dest_dir = "sons/Memes_2026"
if not os.path.exists(dest_dir): os.makedirs(dest_dir)

print(f"Correction du pack Memes_2026...")
headers = {'User-Agent': 'Mozilla/5.0'}

for s in sounds_2026:
    filename = secure_filename(s['name']) + ".mp3"
    path = os.path.join(dest_dir, filename)
    try:
        print(f"  -> {s['name']}...")
        r = requests.get(s['url'], headers=headers, timeout=10)
        if r.status_code == 200:
            with open(path, 'wb') as f:
                f.write(r.content)
        else:
            print(f"  !! Erreur {r.status_code}")
    except Exception as e:
        print(f"  !! Erreur: {e}")

print("Fini !")
