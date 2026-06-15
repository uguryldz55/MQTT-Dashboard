# MQTT Dashboard (Person D)

Web-Dashboard für den MQTT-Demonstrator. Es verbindet sich mit dem Mosquitto-Broker,
zeigt alle eingehenden Nachrichten (`chat/#`) live im Browser an und kann selbst
Nachrichten senden. Anzeige je Nachricht: Absender, Node, Topic und Uhrzeit.

Diese Anleitung beschreibt das Starten auf dem **Raspberry Pi** (Terminal/SSH).

---

## 1. Voraussetzungen

Auf dem Pi müssen Git und Python 3 vorhanden sein (normalerweise schon installiert).
Zur Sicherheit:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip
```

---

## 2. Projekt holen

**Erstes Mal (Repo klonen):**

```bash
cd ~
git clone https://github.com/uguryldz55/MQTT-Dashboard.git
cd MQTT-Dashboard
```

**Später (neue Änderungen holen):**

```bash
cd ~/MQTT-Dashboard
git pull
```

---

## 3. Virtuelle Umgebung erstellen und Pakete installieren

Die virtuelle Umgebung (`.venv`) wird auf dem Pi **neu** erstellt – nicht kopieren.

```bash
cd ~/MQTT-Dashboard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Hinweis: Vor jedem Start muss die Umgebung aktiv sein:
> `source .venv/bin/activate` (im Terminal erscheint dann `(.venv)`).

---

## 4. Konfiguration (Broker und Netzwerk)

Das Dashboard wird über eine `.env`-Datei eingestellt – kein Code ändern nötig.
Die Vorlage `.env.example` einmal kopieren und anpassen:

```bash
cp .env.example .env
nano .env
```

In der `.env` die wichtigen Werte setzen:

```bash
# Broker läuft auf demselben Pi:
MQTT_BROKER_HOST=localhost
# ODER Broker läuft auf einem anderen Pi/Gerät:
# MQTT_BROKER_HOST=<IP-DES-BROKERS>

MQTT_BROKER_PORT=1883
APP_HOST=0.0.0.0
APP_PORT=5000

# Nur falls der Broker Benutzername/Passwort verlangt:
# MQTT_USERNAME=...
# MQTT_PASSWORD=...
```

Speichern in `nano`: `Strg + O`, `Enter`, dann `Strg + X`.

**Wichtig:**
- `APP_HOST=0.0.0.0` ist nötig, damit **andere Geräte** (Laptop, Handy) das
  Dashboard im Browser erreichen können.
- Die `.env`-Datei wird **nicht** zu GitHub hochgeladen (sie steht in `.gitignore`),
  jeder pflegt seine eigene.

> Hinweis zum Broker: Mosquitto muss Verbindungen aus dem Netzwerk erlauben.
> In `/etc/mosquitto/conf.d/` sollte stehen:
> ```
> listener 1883 0.0.0.0
> allow_anonymous true
> ```
> Danach: `sudo systemctl restart mosquitto`

---

## 5. Dashboard starten

```bash
python dashboard.py
```

Erfolgsmeldung im Terminal:

```
[MQTT] Connected to localhost:1883
[MQTT] Subscribed to topic 'chat/#'
```

---

## 6. Dashboard im Browser öffnen

- Auf dem Pi selbst: `http://localhost:5000`
- Von einem anderen Gerät im selben Netzwerk: `http://<IP-DES-PI>:5000`

Die IP des Pi anzeigen:

```bash
hostname -I
```

Beenden: im Terminal `Strg + C`.

---

## 7. Schnelltest (ohne LoRa)

In einem zweiten Terminal eine Testnachricht senden – sie muss sofort im
Dashboard erscheinen:

```bash
mosquitto_pub -h localhost -t chat/msg -m '{"sender":"test","node":"node-1","message":"Hallo vom Pi","timestamp":"2026-01-01T12:00:00Z"}'
```

---

## 8. Optional: Dauerhaft laufen lassen (Autostart per systemd)

Damit das Dashboard nach Neustart automatisch läuft und nicht beim Schließen
der SSH-Sitzung stoppt.

Service-Datei anlegen:

```bash
sudo nano /etc/systemd/system/dashboard.service
```

Inhalt (Benutzernamen ggf. anpassen, hier `pi`):

```ini
[Unit]
Description=MQTT Dashboard
After=network.target

[Service]
WorkingDirectory=/home/pi/MQTT-Dashboard
Environment=MQTT_BROKER_HOST=localhost
Environment=MQTT_BROKER_PORT=1883
Environment=APP_HOST=0.0.0.0
Environment=APP_PORT=5000
ExecStart=/home/pi/MQTT-Dashboard/.venv/bin/python dashboard.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Aktivieren und starten:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now dashboard
```

Status/Logs prüfen:

```bash
sudo systemctl status dashboard
journalctl -u dashboard -f
```

---

## 9. Problembehebung

| Problem | Lösung |
|---|---|
| Status bleibt „Offline / Verbinde neu“ | Broker-IP prüfen; läuft Mosquitto? (`sudo systemctl status mosquitto`) |
| „Connection refused“ | Mosquitto-Listener auf `0.0.0.0` setzen (siehe Abschnitt 4) |
| Anderes Gerät erreicht Seite nicht | `APP_HOST=0.0.0.0` gesetzt? Richtige Pi-IP benutzt? Firewall/Netzwerk prüfen |
| Keine Nachrichten sichtbar | Topic prüfen: sendet die Bridge wirklich auf `chat/...`? |
| `command not found: python` | `source .venv/bin/activate` ausführen oder `python3` benutzen |
