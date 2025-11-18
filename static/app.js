document.addEventListener("DOMContentLoaded", () => {
  const socket = io();
  const chatBox = document.getElementById("chat-box");
  const input = document.getElementById("message");
  const sendBtn = document.getElementById("send");
  const joinBtn = document.getElementById("join");
  const usernameInput = document.getElementById("username");
  const groupInput = document.getElementById("group");
  const joinSection = document.getElementById("join-section");
  const chatSection = document.getElementById("chat-section");

  joinBtn.addEventListener("click", () => {
    const username = usernameInput.value.trim();
    const groupname = groupInput.value.trim();
    if (!username || !groupname) return alert("Enter username & group!");
    socket.emit("join", { username, groupname });
  });

  sendBtn.addEventListener("click", sendMsg);
  input.addEventListener("keypress", e => { if (e.key === "Enter") sendMsg(); });

  function sendMsg() {
    const text = input.value.trim();
    if (!text) return;
    socket.emit("send_message", { text });
    input.value = "";
  }

  socket.on("message", data => {
    appendMsg(data.text);
    if (data.text.includes("created") || data.text.includes("joined")) {
      joinSection.style.display = "none";
      chatSection.style.display = "block";
    }
  });

  socket.on("prompt", data => {
    let answer = "";
    if (data.type === "approve") {
      answer = prompt("Enter username to approve:");
      if (answer) socket.emit("approve_user", { username: answer });
    } else if (data.type === "admin") {
      answer = prompt("Enter username to make admin:");
      if (answer) socket.emit("admin_change", { username: answer });
    } else if (data.type === "kick") {
      answer = prompt("Enter username to kick:");
      if (answer) socket.emit("kick_user", { username: answer });
    }
  });

  function appendMsg(text) {
    const p = document.createElement("p");
    p.textContent = text;
    chatBox.appendChild(p);
    chatBox.scrollTop = chatBox.scrollHeight;
  }
});
