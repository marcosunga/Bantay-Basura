(function () {
  const log = document.getElementById("chat-log");
  const input = document.getElementById("chat-input");
  const sendBtn = document.getElementById("chat-send");
  let sessionId = null;

  function addMessage(text, who, quickReplies) {
    const wrap = document.createElement("div");
    wrap.className = `msg ${who}`;
    wrap.textContent = text;

    if (quickReplies && quickReplies.length) {
      const row = document.createElement("div");
      row.className = "qr-row";
      quickReplies.forEach((qr) => {
        const b = document.createElement("button");
        b.textContent = qr;
        b.addEventListener("click", () => sendMessage(qr));
        row.appendChild(b);
      });
      wrap.appendChild(row);
    }
    log.appendChild(wrap);
    log.scrollTop = log.scrollHeight;
    return wrap;
  }

  function addTyping() {
    const wrap = document.createElement("div");
    wrap.className = "msg bot";
    wrap.id = "typing-indicator";
    wrap.innerHTML = '<span class="typing-dots"><span></span><span></span><span></span></span>';
    log.appendChild(wrap);
    log.scrollTop = log.scrollHeight;
  }

  function removeTyping() {
    const el = document.getElementById("typing-indicator");
    if (el) el.remove();
  }

  async function sendMessage(text) {
    text = (text || input.value).trim();
    if (!text) return;
    input.value = "";
    addMessage(text, "user");
    addTyping();
    sendBtn.disabled = true;

    try {
      const res = await fetch("/api/chatbot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, session_id: sessionId }),
      });
      const data = await res.json();
      sessionId = data.session_id;
      removeTyping();
      addMessage(data.response, "bot", data.quick_replies);
    } catch (e) {
      removeTyping();
      addMessage("Connection issue — please try again in a moment.", "bot");
    } finally {
      sendBtn.disabled = false;
    }
  }

  sendBtn.addEventListener("click", () => sendMessage());
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") sendMessage();
  });

  document.querySelectorAll(".topic-btn").forEach((btn) => {
    btn.addEventListener("click", () => sendMessage(btn.dataset.msg));
  });

  addMessage(
    "Kumusta! I'm Basura Bot. Ask me about segregation, collection schedules, composting, illegal dumping "
    + "reports, or RA 9003 — or tap a topic on the left.",
    "bot",
    ["Segregation rules", "Collection schedule", "File a report"]
  );
})();
