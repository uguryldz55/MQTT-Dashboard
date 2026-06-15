# MQTT Dashboard (Person D)

This is the laptop-only dashboard for the MQTT demonstrator project.

## What it does

- Connects to MQTT broker and subscribes to `chat/#`
- Shows incoming messages live in browser
- Lets you send messages from browser to MQTT
- Displays sender, node, topic, and timestamp

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configure broker

1. Copy `.env.example` values to your shell environment.
2. For Broker A test, set:

```bash
export MQTT_BROKER_HOST="<IP_VON_PERSON_A>"
export MQTT_BROKER_PORT="1883"
```

Optional if broker has auth:

```bash
export MQTT_USERNAME="..."
export MQTT_PASSWORD="..."
```

## Run

```bash
python dashboard.py
```

Open `http://127.0.0.1:5000`.

## Useful quick test (local broker)

If you have a local mosquitto broker:

```bash
mosquitto_pub -h localhost -t chat/msg -m '{"sender":"test","node":"node-x","message":"hello from cli","timestamp":"2026-01-01T12:00:00Z"}'
```
