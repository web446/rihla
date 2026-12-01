/* The chat page (templates/messages/conversation.html).
 *
 * Sending a message is a normal form POST (works even without JavaScript).
 * This file only adds comfort:
 *   - every 6 seconds it asks the server for NEW messages (fetch + JSON) and shows them;
 *   - Enter sends, Shift+Enter makes a new line;
 *   - the "quick question" buttons fill the text box.
 */
(function () {
  "use strict";
  const chat = document.getElementById("chat");
  if (!chat) return;
  const list = chat.querySelector(".chat-list");
  let lastId = Number(chat.dataset.lastId || 0);
  const pollUrl = chat.dataset.pollUrl;            // /messages/<id>/new (empty for a new chat)

  function scrollDown() { list.scrollTop = list.scrollHeight; }
  scrollDown();

  /** One chat bubble, built with textContent (safe) */
  function bubble(message) {
    const item = document.createElement("li");
    item.className = "bubble " + (message.mine ? "mine" : "theirs");
    const text = document.createElement("p");
    text.textContent = message.body;
    const time = document.createElement("span");
    time.className = "bubble-time";
    time.textContent = message.time;
    item.append(text, time);
    return item;
  }

  async function checkForNew() {
    if (document.hidden) return;                     // tab not visible: don't ask for nothing
    try {
      const response = await fetch(pollUrl + "?after=" + lastId, { headers: { Accept: "application/json" } });
      if (!response.ok) return;
      const messages = await response.json();
      messages.forEach(function (message) {
        if (message.id > lastId) {
          list.querySelector(".chat-empty")?.remove();
          list.append(bubble(message));
          lastId = message.id;
        }
      });
      if (messages.length) scrollDown();
    } catch (error) { /* offline for a moment: try again next time */ }
  }
  if (pollUrl) setInterval(checkForNew, 6000);

  // Enter = send, Shift+Enter = new line
  const form = document.querySelector(".chat-form");
  const textarea = form && form.querySelector("textarea");
  if (textarea) {
    const counter = form.querySelector(".chat-count");
    const count = function () { if (counter) counter.textContent = textarea.value.length + " / 1000"; };
    textarea.addEventListener("input", count);
    textarea.addEventListener("keydown", function (event) {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        if (textarea.value.trim()) form.requestSubmit();
      }
    });
    form.addEventListener("submit", function () {
      form.querySelector("button[type=submit]").disabled = true;   // no double send
    });
    document.querySelectorAll("[data-quick]").forEach(function (button) {
      button.addEventListener("click", function () {
        textarea.value = button.dataset.quick;
        textarea.focus();
        count();
      });
    });
    count();
  }
})();
