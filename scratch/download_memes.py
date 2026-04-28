import os
import requests
from werkzeug.utils import secure_filename

sounds = [
  {"title": "67", "url": "https://www.myinstants.com/media/sounds/67_SQlv2Xv.mp3"},
  {"title": "Aller ftg", "url": "https://www.myinstants.com/media/sounds/aller-ftg.mp3"},
  {"title": "Le chien gims", "url": "https://www.myinstants.com/media/sounds/le-chien-gims.mp3"},
  {"title": "Snapchat message", "url": "https://www.myinstants.com/media/sounds/snapchat-message.mp3"},
  {"title": "cat iphone ringtone", "url": "https://www.myinstants.com/media/sounds/cat-iphone-ringtone.mp3"},
  {"title": "ouille aie", "url": "https://www.myinstants.com/media/sounds/ouille-aie.mp3"},
  {"title": "BRUH", "url": "https://www.myinstants.com/media/sounds/bruh.mp3"},
  {"title": "Meme", "url": "https://www.myinstants.com/media/sounds/are-you-out-of-your-mind-greenscreen-change-quality-and-end-wont-cut-off_2.mp3"},
  {"title": "hugooo", "url": "https://www.myinstants.com/media/sounds/hugooo.mp3"},
  {"title": "FAAAH", "url": "https://www.myinstants.com/media/sounds/faaah.mp3"},
  {"title": "tes en calecon ta la BARRE", "url": "https://www.myinstants.com/media/sounds/tes-en-calecon-ta-la-barre.mp3"},
  {"title": "Chuiiii", "url": "https://www.myinstants.com/media/sounds/chuiiii.mp3"},
  {"title": "1,000,000,000 IQ", "url": "https://www.myinstants.com/media/sounds/1-000-000-000-iq.mp3"},
  {"title": "Meow", "url": "https://www.myinstants.com/media/sounds/m-e-o-w.mp3"},
  {"title": "Lysopaine AHH", "url": "https://www.myinstants.com/media/sounds/lysopaine-ahh-entier.mp3"}
]

dest_dir = "sons/Memes_FR"
if not os.path.exists(dest_dir):
    os.makedirs(dest_dir)

print(f"Téléchargement de {len(sounds)} sons dans {dest_dir}...")

for s in sounds:
    name = secure_filename(s['title']) + ".mp3"
    path = os.path.join(dest_dir, name)
    try:
        print(f"Téléchargement : {s['title']}...")
        r = requests.get(s['url'], timeout=10)
        with open(path, 'wb') as f:
            f.write(r.content)
    except Exception as e:
        print(f"Erreur pour {s['title']} : {e}")

print("Fini !")
