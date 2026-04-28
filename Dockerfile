FROM python:3.12-slim

# Installer les dépendances système pour sounddevice et soundfile
RUN apt-get update && apt-get install -y \
    libportaudio2 \
    libasound2-dev \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Exposer le port du Dashboard
EXPOSE 5001

# Lancer l'application
CMD ["python", "app.py"]
