/**
 * MSAI-630 ChatApp — frontend JavaScript
 * Communicates with the FastAPI backend via REST + WebSocket.
 */

const API_BASE = window.location.origin + "/api";
const WS_BASE  = (location.protocol === "https:" ? "wss" : "ws") + "://" + location.host;

// ── State ──────────────────────────────────────────────────────────────────────
let currentUser   = null;   // { id, username }
let currentRoom   = null;   // { id, name, description }
let ws            = null;   // WebSocket

// ── DOM refs ───────────────────────────────────────────────────────────────────
const loginScreen        = document.getElementById("login-screen");
const chatScreen         = document.getElementById("chat-screen");
const loginForm          = document.getElementById("login-form");
const usernameInput      = document.getElementById("username-input");
const roomList           = document.getElementById("room-list");
const messagesContainer  = document.getElementById("messages-container");
const messagesList       = document.getElementById("messages-list");
const messageForm        = document.getElementById("message-form");
const messageInput       = document.getElementById("message-input");
const currentUserBadge   = document.getElementById("current-user-badge");
const logoutBtn          = document.getElementById("logout-btn");
const roomNameHeader     = document.getElementById("room-name-header");
const roomDescHeader     = document.getElementById("room-desc-header");
const onlineCount        = document.getElementById("online-count");
const toast              = document.getElementById("toast");

// ── Utility ────────────────────────────────────────────────────────────────────

function showToast(msg, duration = 3000) {
  toast.textContent = msg;
  toast.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => toast.classList.add("hidden"), duration);
}

function scrollToBottom() {
  messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function formatTime(isoOrNull) {
  if (!isoOrNull) return "";
  const d = new Date(isoOrNull);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

// ── Message rendering ──────────────────────────────────────────────────────────

function appendMessage({ event, sender, content, is_ai, created_at }) {
  const li = document.createElement("li");
  li.className = "message";

  if (event === "join" || event === "leave") {
    li.classList.add("system-message", event);
    li.textContent = content;
    messagesList.appendChild(li);
    scrollToBottom();
    return;
  }

  if (event === "error") {
    li.classList.add("system-message");
    li.innerHTML = `⚠️ ${escapeHtml(content)}`;
    messagesList.appendChild(li);
    scrollToBottom();
    return;
  }

  if (is_ai) li.classList.add("ai-message");

  const senderClass = is_ai ? "msg-sender ai" : "msg-sender";
  const senderDisplay = is_ai ? `🤖 ${escapeHtml(sender)}` : escapeHtml(sender);

  li.innerHTML = `
    <div class="msg-header">
      <span class="${senderClass}">${senderDisplay}</span>
      <span class="msg-time">${formatTime(created_at)}</span>
    </div>
    <div class="msg-content">${escapeHtml(content)}</div>
  `;

  messagesList.appendChild(li);
  scrollToBottom();
}

function showTypingIndicator() {
  removeTypingIndicator();
  const el = document.createElement("div");
  el.className = "typing-indicator";
  el.id = "typing-indicator";
  el.textContent = "🤖 AI Assistant is thinking…";
  messagesList.appendChild(el);
  scrollToBottom();
}

function removeTypingIndicator() {
  const el = document.getElementById("typing-indicator");
  if (el) el.remove();
}

// ── API helpers ────────────────────────────────────────────────────────────────

async function fetchJSON(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

async function loadRooms() {
  const rooms = await fetchJSON(`${API_BASE}/rooms`);
  roomList.innerHTML = "";
  rooms.forEach(room => {
    const li = document.createElement("li");
    li.dataset.roomId   = room.id;
    li.dataset.roomName = room.name;
    li.dataset.roomDesc = room.description;
    li.innerHTML = `<span class="room-hash">#</span> ${escapeHtml(room.name)}`;
    li.addEventListener("click", () => joinRoom(room));
    roomList.appendChild(li);
  });
  return rooms;
}

async function loadHistory(roomId) {
  const messages = await fetchJSON(`${API_BASE}/rooms/${roomId}/messages?limit=50`);
  messagesList.innerHTML = "";
  messages.forEach(m => appendMessage({
    event: "message",
    sender: m.sender,
    content: m.content,
    is_ai: m.is_ai,
    created_at: m.created_at,
  }));
}

// ── WebSocket ──────────────────────────────────────────────────────────────────

function connectWS(roomId, username) {
  if (ws) {
    ws.onclose = null; // prevent reconnect loop
    ws.close();
  }

  const url = `${WS_BASE}/api/ws/${roomId}/${encodeURIComponent(username)}`;
  ws = new WebSocket(url);

  ws.onopen = () => {
    console.info(`[WS] connected to room ${roomId}`);
    messageInput.disabled = false;
    messageInput.focus();
  };

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.event === "ai_response") {
      removeTypingIndicator();
    }
    appendMessage(data);

    // Update online count heuristic when join/leave events arrive
    if (data.event === "join" || data.event === "leave") {
      refreshOnlineCount();
    }
  };

  ws.onerror = (err) => {
    console.error("[WS] error:", err);
    showToast("Connection error — retrying…");
  };

  ws.onclose = () => {
    console.warn("[WS] disconnected");
    messageInput.disabled = true;
    // auto-reconnect after 2 s if we have a current room
    if (currentRoom && currentUser) {
      setTimeout(() => connectWS(currentRoom.id, currentUser.username), 2000);
    }
  };
}

function refreshOnlineCount() {
  // We don't have a dedicated endpoint; keep it simple.
  onlineCount.textContent = "";
}

// ── Room / login flow ──────────────────────────────────────────────────────────

async function joinRoom(room) {
  currentRoom = room;

  // Highlight active room
  document.querySelectorAll(".room-list li").forEach(li => li.classList.remove("active"));
  const activeLi = document.querySelector(`.room-list li[data-room-id="${room.id}"]`);
  if (activeLi) activeLi.classList.add("active");

  // Update header
  roomNameHeader.textContent = `# ${room.name}`;
  roomDescHeader.textContent = room.description;

  // Load message history, then open WS
  messagesList.innerHTML = "";
  messageInput.disabled = true;
  await loadHistory(room.id);
  connectWS(room.id, currentUser.username);
}

// ── Login ──────────────────────────────────────────────────────────────────────

loginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const username = usernameInput.value.trim();
  if (!username) return;

  try {
    const user = await fetchJSON(`${API_BASE}/users`, {
      method: "POST",
      body: JSON.stringify({ username }),
    });
    currentUser = user;
    currentUserBadge.textContent = user.username;

    loginScreen.classList.add("hidden");
    chatScreen.classList.remove("hidden");

    const rooms = await loadRooms();
    if (rooms.length > 0) {
      await joinRoom(rooms[0]);
    }
  } catch (err) {
    showToast(`Error: ${err.message}`);
  }
});

// ── Logout ─────────────────────────────────────────────────────────────────────

logoutBtn.addEventListener("click", () => {
  if (ws) ws.onclose = null, ws.close();
  ws = null;
  currentUser = null;
  currentRoom = null;
  messagesList.innerHTML = "";
  loginScreen.classList.remove("hidden");
  chatScreen.classList.add("hidden");
  usernameInput.value = "";
});

// ── Send message ───────────────────────────────────────────────────────────────

messageForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const content = messageInput.value.trim();
  if (!content || !ws || ws.readyState !== WebSocket.OPEN) return;

  ws.send(JSON.stringify({ content }));
  messageInput.value = "";

  // Show typing indicator if the message starts with @ai
  if (content.toLowerCase().startsWith("@ai")) {
    showTypingIndicator();
  }
});

// ── Init ───────────────────────────────────────────────────────────────────────

(async function init() {
  // Health check
  try {
    await fetchJSON(window.location.origin + "/health");
  } catch {
    showToast("Server unavailable — please start the backend.", 0);
  }
})();
