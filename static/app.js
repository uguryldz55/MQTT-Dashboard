// Referenzen auf die wichtigen HTML-Elemente einmalig holen.
const messagesDiv = document.getElementById("messages");
const sendForm = document.getElementById("send-form");
const sendStatus = document.getElementById("send-status");
const sendButton = document.getElementById("send-button");
const connectionIndicator = document.getElementById("connection-indicator");
const connectionText = document.getElementById("connection-text");
// Elemente fuer die Demo-Features (Zaehler, Nodes, Filter, Buttons).
const messageCountEl = document.getElementById("message-count");
const nodeCountEl = document.getElementById("node-count");
const activeNodesEl = document.getElementById("active-nodes");
const nodeFilterEl = document.getElementById("node-filter");
const clearButton = document.getElementById("clear-button");
const demoToggle = document.getElementById("demo-toggle");

// Laufender Zustand fuer die Demo-Anzeige.
let messageCount = 0;                 // Anzahl empfangener Nachrichten
const nodeColors = new Map();         // Node-Name -> feste Farbe
let activeFilter = "";                // aktuell gewaehlter Node-Filter ("" = alle)

// Farbpalette, damit sich Nachrichten je Node farblich unterscheiden.
const NODE_PALETTE = [
  "#2563eb", "#16a34a", "#db2777", "#d97706",
  "#7c3aed", "#0891b2", "#dc2626", "#4d7c0f",
];

// Liefert (und vergibt bei Bedarf) eine feste Farbe fuer einen Node.
function colorForNode(node) {
  if (!nodeColors.has(node)) {
    nodeColors.set(node, NODE_PALETTE[nodeColors.size % NODE_PALETTE.length]);
  }
  return nodeColors.get(node);
}

// Aktualisiert die Live-Zaehler (Nachrichten + Anzahl Nodes).
function updateStats() {
  messageCountEl.textContent = String(messageCount);
  nodeCountEl.textContent = String(nodeColors.size);
}

// Baut die Node-Filter-Auswahl und die farbigen Node-Chips neu auf.
function renderNodes() {
  // Filter-Dropdown: aktuelle Auswahl merken, Optionen neu setzen.
  nodeFilterEl.innerHTML = '<option value="">Alle Nodes</option>';
  for (const node of nodeColors.keys()) {
    const option = document.createElement("option");
    option.value = node;
    option.textContent = node;
    if (node === activeFilter) option.selected = true;
    nodeFilterEl.appendChild(option);
  }

  // Farbige Chips der zuletzt gesehenen Nodes.
  activeNodesEl.innerHTML = "";
  for (const [node, color] of nodeColors.entries()) {
    const chip = document.createElement("span");
    chip.className = "node-chip";
    chip.style.setProperty("--node-color", color);
    chip.textContent = node;
    activeNodesEl.appendChild(chip);
  }
}

// Blendet Nachrichten passend zum aktuellen Node-Filter ein/aus.
function applyFilter() {
  for (const el of messagesDiv.children) {
    const node = el.dataset.node || "";
    el.style.display = !activeFilter || node === activeFilter ? "" : "none";
  }
}

// Zeigt eine Statusmeldung unter dem Formular an (neutral/erfolg/fehler).
function setStatus(text, type = "neutral") {
  sendStatus.textContent = text;
  sendStatus.className =
    type === "success"
      ? "status-success"
      : type === "error"
        ? "status-error"
        : "status-neutral";
}

// Aktualisiert die Verbindungsanzeige (Punkt + Text) je nach Broker-Status.
function setConnectionStatus(status) {
  let label = "Offline";
  const normalized = (status || "offline").toLowerCase();

  // Englische Statuswerte in deutsche Beschriftungen uebersetzen.
  if (normalized === "connected") label = "Verbunden";
  if (normalized === "reconnecting") label = "Verbinde neu";

  // Alte Status-Klassen entfernen und passende neue Klasse setzen (Farbe).
  connectionIndicator.classList.remove("status-connected", "status-reconnecting", "status-offline");
  connectionIndicator.classList.add(`status-${normalized}`);
  connectionText.textContent = label;
}

// Wandelt einen Zeitstempel in eine lesbare lokale Datums-/Uhrzeitanzeige um.
function formatTimestamp(ts) {
  const date = new Date(ts);
  if (Number.isNaN(date.getTime())) return ts; // ungueltiges Datum -> Rohwert
  return date.toLocaleString();
}

// Erstellt fuer eine Nachricht eine HTML-Karte und fuegt sie oben ein.
function renderMessage(msg) {
  const sender = msg.sender || "unknown-sender";
  const node = msg.node || "unknown-node";
  const topic = msg.topic || "unknown-topic";

  // Node registrieren (Farbe vergeben) und Statistik/Filter aktualisieren.
  const isNewNode = !nodeColors.has(node);
  const color = colorForNode(node);
  messageCount += 1;
  if (isNewNode) renderNodes();
  updateStats();

  const wrapper = document.createElement("article");
  wrapper.className = "message";
  // Node am Element merken (fuer den Filter) und Farbe als Variable setzen.
  wrapper.dataset.node = node;
  wrapper.style.setProperty("--node-color", color);

  // Kopfzeile mit farbigem Node-Punkt, Absender, Node, Topic und Zeit.
  const head = document.createElement("div");
  head.className = "head";
  const dot = document.createElement("span");
  dot.className = "node-dot";
  head.appendChild(dot);
  const headText = document.createElement("span");
  headText.textContent = `Sender: ${sender} · Node: ${node} · Topic: ${topic} · ${formatTimestamp(msg.timestamp)}`;
  head.appendChild(headText);

  // Eigentlicher Nachrichtentext.
  const body = document.createElement("div");
  body.className = "body";
  body.textContent = msg.message;

  wrapper.appendChild(head);
  wrapper.appendChild(body);
  // Beim aktiven Filter fremde Nodes gleich ausblenden.
  if (activeFilter && node !== activeFilter) wrapper.style.display = "none";
  // prepend = neueste Nachricht erscheint ganz oben.
  messagesDiv.prepend(wrapper);
}

// Laedt beim Oeffnen der Seite den bisherigen Nachrichtenverlauf nach.
async function loadHistory() {
  try {
    const resp = await fetch("/history");
    const list = await resp.json();
    // reverse(), damit nach dem prepend die Reihenfolge wieder stimmt.
    for (const msg of list.reverse()) {
      renderMessage(msg);
    }
  } catch (err) {
    setStatus(`Verlauf konnte nicht geladen werden: ${err}`, "error");
  }
}

// Fragt den aktuellen Broker-Verbindungsstatus vom Server ab.
async function loadConnectionStatus() {
  try {
    const resp = await fetch("/status");
    const data = await resp.json();
    setConnectionStatus(data.mqtt_status);
  } catch (_err) {
    setConnectionStatus("offline");
  }
}

// Sendet das Formular: Nachricht per POST an /send schicken.
async function sendMessage(event) {
  event.preventDefault();          // normales Neuladen der Seite verhindern
  setStatus("");
  sendButton.disabled = true;      // Doppelklick waehrend des Sendens verhindern
  sendButton.textContent = "Senden...";

  // Eingaben aus dem Formular auslesen.
  const sender = document.getElementById("sender").value.trim();
  const node = document.getElementById("node").value.trim();
  const message = document.getElementById("message").value.trim();

  try {
    // Daten als JSON an den Server senden.
    const resp = await fetch("/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sender, node, message }),
    });

    // Antwort pruefen; bei Fehler eine Ausnahme werfen.
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      throw new Error(data.error || "Senden fehlgeschlagen");
    }

    // Erfolg: Eingabefeld leeren und Erfolgsmeldung zeigen.
    document.getElementById("message").value = "";
    setStatus("Nachricht erfolgreich gesendet.", "success");
  } catch (err) {
    setStatus(`Fehler beim Senden: ${err.message}`, "error");
  } finally {
    // Sende-Button in jedem Fall wieder aktivieren.
    sendButton.disabled = false;
    sendButton.textContent = "Senden";
  }
}

// WebSocket-Verbindung (SocketIO) zum Server fuer die Echtzeit-Anzeige.
const socket = io();

// Verbindung steht: Status melden und aktuellen Broker-Status laden.
socket.on("connect", () => {
  setStatus("Echtzeit-Verbindung aktiv.", "success");
  loadConnectionStatus();
});

// Echtzeit-Verbindung verloren: Hinweis anzeigen.
socket.on("disconnect", () => {
  setStatus("Echtzeit-Verbindung verloren. Neuverbindung...", "error");
  setConnectionStatus("reconnecting");
});

// Neue MQTT-Nachricht vom Server empfangen -> sofort anzeigen.
socket.on("mqtt_message", (msg) => {
  renderMessage(msg);
});

// Geaenderter Broker-Status vom Server -> Anzeige aktualisieren.
socket.on("mqtt_status", (payload) => {
  setConnectionStatus(payload?.status || "offline");
});

// Leert die Nachrichtenliste und setzt Zaehler, Nodes und Filter zurueck.
function clearMessages() {
  messagesDiv.innerHTML = "";
  messageCount = 0;
  nodeColors.clear();
  activeFilter = "";
  renderNodes();
  updateStats();
}

// Schaltet den Demo-Modus (grosse Schrift/Beamer) ein oder aus und merkt ihn.
function setDemoMode(enabled) {
  document.body.classList.toggle("demo-mode", enabled);
  demoToggle.classList.toggle("active", enabled);
  localStorage.setItem("demoMode", enabled ? "1" : "0");
}

// Formular-Absenden mit unserer Sende-Funktion verknuepfen.
sendForm.addEventListener("submit", sendMessage);

// Node-Filter: Auswahl merken und Anzeige entsprechend filtern.
nodeFilterEl.addEventListener("change", () => {
  activeFilter = nodeFilterEl.value;
  applyFilter();
});

// "Leeren"-Button: Liste zuruecksetzen.
clearButton.addEventListener("click", clearMessages);

// Demo-Modus-Button: umschalten.
demoToggle.addEventListener("click", () => {
  setDemoMode(!document.body.classList.contains("demo-mode"));
});

// Beim Laden: Demo-Modus aus letzter Sitzung wiederherstellen.
setDemoMode(localStorage.getItem("demoMode") === "1");

// Beim Laden der Seite Verlauf und Status einmalig holen.
loadHistory();
loadConnectionStatus();
