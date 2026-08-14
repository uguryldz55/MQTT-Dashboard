import csv
import json
import os
import re
from datetime import datetime, timezone
from threading import Lock

import paho.mqtt.client as mqtt
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_socketio import SocketIO

# Liest eine vorhandene .env-Datei ein und stellt deren Werte als
# Umgebungsvariablen bereit. So kann die Konfiguration (Broker-IP usw.)
# einfach in einer .env-Datei gepflegt werden, ohne Code zu aendern.
load_dotenv()


# Liefert die aktuelle Uhrzeit als ISO-String in UTC (z. B. fuer Zeitstempel).
def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Konfiguration des Dashboards. Alle Werte werden aus Umgebungsvariablen (.env)
# gelesen, mit sinnvollen Standardwerten. Dadurch ist nichts fest im Code
# "verdrahtet" und das Dashboard kann ohne Code-Aenderung an einen anderen
# Broker (z. B. den Pi von Waleed) angebunden werden.
class DashboardConfig:
    MQTT_BROKER_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")   # IP/Hostname des Brokers
    MQTT_BROKER_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))   # Standard-MQTT-Port
    MQTT_USERNAME = os.getenv("MQTT_USERNAME", "")                  # optionaler Benutzername
    MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")                  # optionales Passwort
    MQTT_TOPIC_SUB = os.getenv("MQTT_TOPIC_SUB", "chat/#")          # Topic, das wir abonnieren (# = alles darunter)
    MQTT_TOPIC_PUB = os.getenv("MQTT_TOPIC_PUB", "chat/msg")        # Topic, auf das wir senden
    MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "dashboard-client-d")
    DASHBOARD_SENDER_NAME = os.getenv("DASHBOARD_SENDER_NAME", "Person-D-Dashboard")
    # Protokoll aller eingehenden Nachrichten als CSV (Nachweis fuer die Praesentation).
    MESSAGE_LOG_ENABLED = os.getenv("MESSAGE_LOG_ENABLED", "true").lower() == "true"
    MESSAGE_LOG_FILE = os.getenv("MESSAGE_LOG_FILE", "messages_log.csv")
    APP_HOST = os.getenv("APP_HOST", "127.0.0.1")                   # Adresse, auf der der Webserver laeuft
    APP_PORT = int(os.getenv("APP_PORT", "5000"))                  # Port des Webservers
    APP_DEBUG = os.getenv("APP_DEBUG", "true").lower() == "true"


# Flask-Webserver erstellen und SocketIO einrichten.
# SocketIO ermoeglicht die Echtzeit-Verbindung (WebSocket) zum Browser,
# damit neue Nachrichten sofort angezeigt werden – ohne Neuladen der Seite.
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "mqtt-dashboard-secret")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
config = DashboardConfig()

# Zwischenspeicher fuer die letzten Nachrichten im Arbeitsspeicher.
# Der Lock schuetzt die Liste, da MQTT in einem eigenen Thread laeuft.
messages = []
messages_lock = Lock()
MAX_MESSAGES = 200          # mehr als 200 Nachrichten werden nicht aufbewahrt
mqtt_status = "offline"     # aktueller Verbindungsstatus zum Broker
mqtt_status_lock = Lock()
log_lock = Lock()           # schuetzt das Schreiben in die CSV-Logdatei


# Haengt eine eingehende Nachricht an die CSV-Logdatei an.
# Spalten: Zeit, Sender, Node, Topic, Nachricht (Nachweis fuer die Praesentation).
def log_message_to_csv(message: dict) -> None:
    if not config.MESSAGE_LOG_ENABLED:
        return
    try:
        with log_lock:
            # Existiert die Datei noch nicht, zuerst die Kopfzeile schreiben.
            file_exists = os.path.exists(config.MESSAGE_LOG_FILE)
            with open(config.MESSAGE_LOG_FILE, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["Zeit", "Sender", "Node", "Topic", "Nachricht"])
                writer.writerow([
                    message.get("received_at", ""),
                    message.get("sender", ""),
                    message.get("node", ""),
                    message.get("topic", ""),
                    message.get("message", ""),
                ])
    except OSError as exc:
        # Ein Schreibfehler darf das Dashboard nicht zum Absturz bringen.
        print(f"[LOG] CSV-Log fehlgeschlagen: {exc}")


# Setzt den Broker-Verbindungsstatus und meldet ihn sofort an alle Browser.
def set_mqtt_status(status: str) -> None:
    global mqtt_status
    with mqtt_status_lock:
        mqtt_status = status
    socketio.emit("mqtt_status", {"status": status, "updated_at": utc_now_iso()})


# Liest den aktuellen Verbindungsstatus (thread-sicher) aus.
def get_mqtt_status() -> str:
    with mqtt_status_lock:
        return mqtt_status


# Speichert eine neue Nachricht und schickt sie per WebSocket an den Browser.
def push_message(message: dict) -> None:
    with messages_lock:
        messages.append(message)
        # Aelteste Nachricht entfernen, damit die Liste nicht unbegrenzt waechst.
        if len(messages) > MAX_MESSAGES:
            messages.pop(0)

    # Nachricht zusaetzlich in die CSV-Logdatei schreiben (Beleg fuer Praesentation).
    log_message_to_csv(message)

    # "mqtt_message"-Event an alle verbundenen Browser senden (Live-Anzeige).
    socketio.emit("mqtt_message", message)


# Wandelt eine rohe MQTT-Nachricht in ein einheitliches Format um.
# Erwartet wird JSON mit den Feldern sender/node/message/timestamp.
# Ist die Nachricht kein JSON, wird der Rohtext als Nachricht verwendet.
def parse_payload(raw_payload: bytes, topic: str) -> dict:
    payload_text = raw_payload.decode("utf-8", errors="replace")
    now = utc_now_iso()
    # Standardwerte, falls einzelne Felder fehlen.
    sender = "unknown"
    node = "unknown"
    text = payload_text
    timestamp = now

    # Versuchen, die Nachricht als JSON zu lesen und die Felder auszulesen.
    try:
        parsed = json.loads(payload_text)
        if isinstance(parsed, dict):
            sender = str(parsed.get("sender", sender))
            node = str(parsed.get("node", node))
            text = str(parsed.get("message", parsed.get("text", text)))
            timestamp = str(parsed.get("timestamp", now))
    except json.JSONDecodeError:
        pass  # kein JSON -> Rohtext wird verwendet

    # Ist kein Node bekannt, versuchen wir ihn aus Topic/Text zu erraten.
    if node == "unknown":
        node = infer_node_name(topic, payload_text)

    # Vereinheitlichtes Nachrichten-Objekt fuer Anzeige und Speicherung.
    return {
        "topic": topic,
        "sender": sender,
        "node": node,
        "message": text,
        "timestamp": timestamp,
        "received_at": now,
    }


# Versucht, einen Node-Namen (z. B. "node-1") aus dem Topic oder dem
# Nachrichtentext zu erkennen, falls er nicht ausdruecklich angegeben wurde.
def infer_node_name(topic: str, payload_text: str) -> str:
    # Zuerst die einzelnen Teile des Topics pruefen.
    topic_parts = [part for part in topic.split("/") if part]
    for part in topic_parts:
        if re.search(r"node[-_ ]?\d+", part, re.IGNORECASE):
            return part

    # Danach den Nachrichtentext nach einem Muster wie "node-2" durchsuchen.
    payload_match = re.search(r"\b(node[-_ ]?\d+)\b", payload_text, re.IGNORECASE)
    if payload_match:
        return payload_match.group(1)

    return "unknown"


# Erstellt und konfiguriert den MQTT-Client inklusive aller Callbacks.
def build_mqtt_client() -> mqtt.Client:
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=config.MQTT_CLIENT_ID,
        protocol=mqtt.MQTTv311,
    )

    # Falls der Broker eine Anmeldung verlangt, Zugangsdaten setzen.
    if config.MQTT_USERNAME:
        client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)

    # Wird aufgerufen, sobald die Verbindung zum Broker hergestellt ist.
    def on_connect(client, _userdata, _flags, reason_code, _properties=None):
        if reason_code == 0:
            set_mqtt_status("connected")
            print(
                f"[MQTT] Connected to {config.MQTT_BROKER_HOST}:{config.MQTT_BROKER_PORT}"
            )
            # Nach erfolgreicher Verbindung das gewuenschte Topic abonnieren.
            client.subscribe(config.MQTT_TOPIC_SUB)
            print(f"[MQTT] Subscribed to topic '{config.MQTT_TOPIC_SUB}'")
        else:
            set_mqtt_status("reconnecting")
            print(f"[MQTT] Failed to connect. reason_code={reason_code}")

    # Wird aufgerufen, wenn die Verbindung zum Broker abbricht.
    # Signatur der paho-mqtt-2.x-API (VERSION2): inkl. disconnect_flags.
    def on_disconnect(_client, _userdata, _disconnect_flags, reason_code, _properties=None):
        if reason_code == 0:
            set_mqtt_status("offline")        # sauber getrennt
        else:
            set_mqtt_status("reconnecting")   # unerwarteter Abbruch
        print(f"[MQTT] Disconnected. reason_code={reason_code}")

    # Wird bei jeder eingehenden Nachricht aufgerufen.
    def on_message(_client, _userdata, msg):
        parsed = parse_payload(msg.payload, msg.topic)
        push_message(parsed)

    # Callbacks am Client registrieren.
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    # Automatische Wiederverbindung mit ansteigender Wartezeit (1s bis 30s).
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    return client


# Globalen MQTT-Client einmalig erstellen.
mqtt_client = build_mqtt_client()


# Startseite: liefert die HTML-Seite und uebergibt Konfigurationswerte
# (Broker, Topics, Absendername) zur Anzeige im Browser.
@app.route("/")
def index():
    return render_template(
        "index.html",
        broker_host=config.MQTT_BROKER_HOST,
        broker_port=config.MQTT_BROKER_PORT,
        topic_sub=config.MQTT_TOPIC_SUB,
        topic_pub=config.MQTT_TOPIC_PUB,
        sender_name=config.DASHBOARD_SENDER_NAME,
    )


# Liefert die letzten 100 Nachrichten als JSON, damit eine neu geoeffnete
# Seite sofort den bisherigen Verlauf anzeigen kann.
@app.route("/history")
def history():
    with messages_lock:
        return jsonify(messages[-100:])


# Liefert den aktuellen Verbindungsstatus zum Broker als JSON.
@app.route("/status")
def status():
    return jsonify({"mqtt_status": get_mqtt_status()})


# Nimmt eine Nachricht aus dem Browser entgegen und veroeffentlicht sie
# ueber MQTT auf dem Sende-Topic (chat/msg).
@app.post("/send")
def send_message():
    data = request.get_json(silent=True) or {}
    # Eingaben auslesen und bereinigen.
    text = str(data.get("message", "")).strip()
    node = str(data.get("node", "dashboard")).strip() or "dashboard"
    sender = str(data.get("sender", config.DASHBOARD_SENDER_NAME)).strip()

    # Leere Nachrichten werden abgelehnt.
    if not text:
        return jsonify({"ok": False, "error": "Message must not be empty"}), 400

    # Nachricht als JSON aufbauen (gleiches Format, das wir auch empfangen).
    payload = {
        "sender": sender,
        "node": node,
        "message": text,
        "timestamp": utc_now_iso(),
    }

    # Nachricht an den Broker senden und Erfolg pruefen.
    mqtt_info = mqtt_client.publish(config.MQTT_TOPIC_PUB, json.dumps(payload), qos=0)
    if mqtt_info.rc != mqtt.MQTT_ERR_SUCCESS:
        return jsonify({"ok": False, "error": f"MQTT publish failed: rc={mqtt_info.rc}"}), 500

    return jsonify({"ok": True, "payload": payload})


# Baut die Verbindung zum Broker auf und startet den MQTT-Hintergrund-Thread.
# Schlaegt die Verbindung fehl, laeuft das Dashboard trotzdem weiter und
# versucht automatisch, sich spaeter neu zu verbinden.
def connect_mqtt() -> None:
    set_mqtt_status("reconnecting")
    try:
        mqtt_client.connect(config.MQTT_BROKER_HOST, config.MQTT_BROKER_PORT, keepalive=60)
        mqtt_client.loop_start()  # MQTT-Schleife in eigenem Thread starten
    except Exception as exc:
        set_mqtt_status("offline")
        print(f"[MQTT] Initial connect failed: {exc}")
        print("[MQTT] Dashboard is running, will reconnect automatically when broker is reachable.")


# Einstiegspunkt: zuerst mit dem Broker verbinden, dann den Webserver starten.
if __name__ == "__main__":
    connect_mqtt()
    socketio.run(
        app,
        host=config.APP_HOST,
        port=config.APP_PORT,
        debug=config.APP_DEBUG,
        allow_unsafe_werkzeug=True,
    )
