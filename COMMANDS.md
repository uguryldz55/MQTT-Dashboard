# COMMANDS — Terminal-Spickzettel (Person D, Dashboard)

Alle Befehle, die ich in der Uni / mit dem Team brauche. Kopieren & einfügen.

---

# 🟢 TEAM-HANDOUT (an alle weitergeben)

Damit eine Nachricht bei **allen** ankommt, müssen Broker, Port und Topic bei
jedem gleich sein. Es gibt **einen** gemeinsamen Broker – nicht jeder seinen eigenen.

| Was    | Wert                             |
|--------|----------------------------------|
| WLAN   | `HTW-MQTT` (Passwort `12345678`) |
| Broker | `192.168.137.1`                  |
| Port   | `1883`                           |
| Topic  | `htw/mqtt/chat`                  |
| Dashboard im Browser | `http://<HOST-IP>:5050` (aktuelle IP mit `ipconfig getifaddr en0` prüfen) |

> **Hinweis:** `<HOST-IP>` = Netz-IP des Rechners, auf dem das Dashboard läuft.
> Der Hotspot (DHCP) vergibt bei jeder Verbindung eine **neue** IP – daher nicht
> fest eintragen, sondern kurz prüfen:
> - **Mac:** `ipconfig getifaddr en0`
> - **Windows:** `ipconfig` → „IPv4-Adresse" (die `192.168.137.x`)
> - **Linux/Pi:** `hostname -I`

**Die 3 goldenen Regeln:**
1. Immer **`-h 192.168.137.1`** mitgeben. Ohne `-h` sendet man an den *eigenen*
   Rechner (localhost) → dann sieht es niemand außer einem selbst.
2. Topic **exakt** `htw/mqtt/chat` (nicht `chat`, nicht vertippen).
3. Für Name + Farbe im Dashboard im **JSON-Format** senden (siehe unten).

### Mosquitto installieren (einmalig)
- **Mac:** `brew install mosquitto`
- **Windows:** Installer von https://mosquitto.org/download/ → installiert nach
  `C:\Program Files\mosquitto\` (danach oft nicht im PATH → vollen Pfad nutzen).

### Nachricht senden
**Mac / Linux:**
```bash
mosquitto_pub -h 192.168.137.1 -t htw/mqtt/chat -m '{"sender":"NAME","node":"node-1","message":"Text"}'
```
**Windows (PowerShell), voller Pfad:**
```powershell
& "C:\Program Files\mosquitto\mosquitto_pub.exe" -h 192.168.137.1 -t htw/mqtt/chat -m '{"sender":"NAME","node":"node-1","message":"Text"}'
```

### Nachrichten mithören
**Mac / Linux:**
```bash
mosquitto_sub -h 192.168.137.1 -t 'htw/mqtt/#' -v
```
**Windows (PowerShell):**
```powershell
& "C:\Program Files\mosquitto\mosquitto_sub.exe" -h 192.168.137.1 -t htw/mqtt/# -v
```

### JSON-Format (für Name, Node & Farbe im Dashboard)
```json
{"sender":"Name", "node":"node-1", "message":"Text"}
```
Reiner Text geht auch, erscheint aber als Sender/Node = „unknown".

### Häufige Fehler
| Problem | Ursache | Lösung |
|---|---|---|
| „mosquitto_pub … nicht erkannt" | nicht installiert / nicht im PATH | installieren bzw. vollen Pfad nutzen |
| Nur ich sehe meine Nachricht | `-h` fehlt → localhost | immer `-h 192.168.137.1` |
| Kommt nicht im Dashboard an | falsches Topic | exakt `htw/mqtt/chat` |
| Sender/Node = „unknown" | reiner Text statt JSON | JSON-Format senden |

---

# 🔵 Persönliche Notizen (Person D)

Meine echten Werte (aus .env):
- Broker Uni-Hotspot : 192.168.137.1 : 1883   (WiFi HTW-MQTT, PW 12345678)
- Broker Tailscale   : 100.112.69.80  : 1883   (nur wenn Waleed geshared hat)
- Sub-Topic (hoeren) : htw/mqtt/#
- Pub-Topic (senden) : htw/mqtt/chat
- Dashboard laeuft auf: Port 5050  (APP_HOST=0.0.0.0)

Platzhalter unten: <BROKER> = eine der Broker-IPs oben.

---

## 0. Einmal pro Terminal-Sitzung

```bash
cd ~/Desktop/MQTT          # ins Projekt (auf dem Pi: cd ~/MQTT-Dashboard)
source .venv/bin/activate  # virtuelle Umgebung aktiv -> Prompt zeigt (.venv)
```

Falls mosquitto-Clients fehlen (fuer pub/sub-Tests):
```bash
# macOS:
brew install mosquitto

###  brew services start mosquitto ###

# Raspberry Pi / Linux:
sudo apt install -y mosquitto-clients
```

---

## 1. In der Uni: Broker auf Uni-Hotspot umstellen

Mit WiFi HTW-MQTT verbinden (PW 12345678), Tailscale AUS. Dann in .env:
```bash
MQTT_BROKER_HOST=192.168.137.1
MQTT_BROKER_PORT=1883
```
(Datei oeffnen: `nano .env` , speichern: Strg+O, Enter, Strg+X)

Tailscale bei Bedarf aus/an:
```bash
tailscale down    # aus  (fuer Uni-Hotspot)
tailscale up      # an   (fuer Remote)
tailscale status  # welche Geraete sehe ich?
```

---

## 2. Erreiche ich den Broker ueberhaupt? (VOR dem Start testen)

```bash
nc -z -G 5 <BROKER> 1883 && echo "ERREICHBAR" || echo "NICHT erreichbar"
```
Beispiel Uni:
```bash
nc -z -G 5 192.168.137.1 1883 && echo "ERREICHBAR" || echo "NICHT erreichbar"
```
NICHT erreichbar -> falsches WiFi? falsche IP? Broker aus? Firewall?

---

## 3. Dashboard starten

```bash
python dashboard.py
```
Erfolg im Terminal:
```
[MQTT] Connected to <BROKER>:1883
[MQTT] Subscribed to topic 'htw/mqtt/#'
```
Beenden: Strg + C

Im Browser oeffnen (auf meinem Laptop):
```
http://localhost:5050
```

---

## 4. Meine IP finden (damit andere mein Dashboard oeffnen)

```bash
ipconfig getifaddr en0    # meine WiFi-IP (gleiches Netz), z.B. 192.168.x.x
tailscale ip -4           # meine Tailscale-IP (100.x), falls remote
```
Andere oeffnen dann im Browser:
```
http://<MEINE-IP>:5050
```

---

## 5. Empfang testen (jemand sendet -> erscheint im Dashboard)

Testnachricht senden (aus MEINEM oder Waleeds Terminal):
```bash
mosquitto_pub -h <BROKER> -t htw/mqtt/chat \
  -m '{"sender":"ugur","node":"node-1","message":"Testnachricht","timestamp":"2026-07-03T12:00:00Z"}'
```
-> muss SOFORT im Dashboard erscheinen.

Rohtext-Test (kein JSON, sollte trotzdem angezeigt werden):
```bash
mosquitto_pub -h <BROKER> -t htw/mqtt/chat -m "nur ein Text"
```

Node-2-Test:
```bash
mosquitto_pub -h <BROKER> -t htw/mqtt/node2 -m "hallo von node 2"
```

---

## 6. Mithoeren: alles was ueber den Broker laeuft (Debug)

```bash
mosquitto_sub -h <BROKER> -t 'htw/mqtt/#' -v
```
Zeigt live jede Nachricht mit Topic. Beenden: Strg + C.
Wichtig fuer B1: hier sehe ich das ECHTE Format der LoRa-Bridge.

Wirklich ALLES auf dem Broker sehen (alle Topics):
```bash
mosquitto_sub -h <BROKER> -t '#' -v
```

---

## 7. Senden testen (Dashboard -> Broker)

Im Browser Text eingeben + "Senden" klicken.
Gegenprobe in zweitem Terminal:
```bash
mosquitto_sub -h <BROKER> -t 'htw/mqtt/#' -v
```
-> meine gesendete Nachricht muss dort auftauchen.

---

## 8. HTTP-Endpunkte direkt pruefen (ohne Browser)

```bash
curl http://localhost:5050/status              # Broker-Verbindungsstatus
curl http://localhost:5050/history             # letzte Nachrichten (JSON)
curl -X POST http://localhost:5050/send \
  -H "Content-Type: application/json" \
  -d '{"message":"per curl","node":"dashboard","sender":"ugur"}'
```

---

## 9. Schnell-Ablauf fuer den Team-Test (Reihenfolge)

```bash
# 1. richtiges Netz (Uni-Hotspot) + Tailscale aus
tailscale down
# 2. .env auf 192.168.137.1 gesetzt? (nano .env pruefen)
# 3. Broker erreichbar?
nc -z -G 5 192.168.137.1 1883 && echo OK
# 4. Dashboard starten
source .venv/bin/activate && python dashboard.py
# 5. Browser: http://localhost:5050
# 6. Testnachricht (zweites Terminal):
mosquitto_pub -h 192.168.137.1 -t htw/mqtt/chat -m '{"sender":"ugur","node":"node-1","message":"Test","timestamp":"2026-07-03T12:00:00Z"}'
# 7. erscheint im Browser? -> meine Seite funktioniert
```

---

## 10. Problembehebung (Kurz)

| Problem | Befehl / Loesung |
|---|---|
| command not found: python | `source .venv/bin/activate` |
| Broker nicht erreichbar | `nc -z -G 5 <BROKER> 1883` ; WiFi/IP pruefen |
| Status bleibt offline | richtiger Broker in .env? Broker laeuft? |
| Andere erreichen Seite nicht | meine IP statt localhost? macOS-Firewall? Port :5050? |
| mosquitto_pub: command not found | `brew install mosquitto` (mac) / `apt install mosquitto-clients` |
| Keine Nachrichten sichtbar | Topic pruefen: senden Kollegen auf htw/mqtt/... ? |
| Port belegt | anderer Prozess auf 5050? `lsof -i :5050` |
