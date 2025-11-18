from flask import Flask, render_template
from flask_socketio import SocketIO, emit
import time
import socket
import threading
import pickle


app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

chat_socket = None
alive = False
username = ""
groupname = ""


def listen_to_server(sock):
    """Continuously listens to the TCP server and sends messages to web via SocketIO"""
    global alive
    while alive:
        try:
            msg = sock.recv(1024).decode("utf-8")
            if not msg:
                break

            if msg == "/viewRequests":
                sock.send(b".")
                response = sock.recv(1024).decode("utf-8")
                if response == "/sendingData":
                    sock.send(b"/readyForData")
                    data = pickle.loads(sock.recv(1024))
                    if not data:
                        socketio.emit("message", {"text": "No pending requests."})
                    else:
                        socketio.emit("message", {"text": "Pending Requests: " + ", ".join(data)})
                else:
                    socketio.emit("message", {"text": response})

            elif msg == "/approveRequest":
                sock.send(b".")
                response = sock.recv(1024).decode("utf-8")
                if response == "/proceed":
                    socketio.emit("prompt", {"type": "approve"})
                else:
                    socketio.emit("message", {"text": response})

            elif msg == "/disconnect":
                sock.send(b".")
                alive = False
                socketio.emit("message", {"text": "Disconnected from chat."})
                break

            elif msg == "/allMembers":
                sock.send(b".")
                data = pickle.loads(sock.recv(1024))
                socketio.emit("message", {"text": "All Members: " + ", ".join(data)})

            elif msg == "/onlineMembers":
                sock.send(b".")
                data = pickle.loads(sock.recv(1024))
                socketio.emit("message", {"text": "Online Members: " + ", ".join(data)})

            elif msg == "/changeAdmin":
                sock.send(b".")
                response = sock.recv(1024).decode("utf-8")
                if response == "/proceed":
                    socketio.emit("prompt", {"type": "admin"})
                else:
                    socketio.emit("message", {"text": response})

            elif msg == "/whoAdmin":
                sock.send(groupname.encode())
                socketio.emit("message", {"text": sock.recv(1024).decode()})

            elif msg == "/kickMember":
                sock.send(b".")
                response = sock.recv(1024).decode("utf-8")
                if response == "/proceed":
                    socketio.emit("prompt", {"type": "kick"})
                else:
                    socketio.emit("message", {"text": response})

            elif msg == "/kicked":
                alive = False
                socketio.emit("message", {"text": "You have been kicked."})
                break

            else:
                socketio.emit("message", {"text": msg})

        except Exception as e:
            socketio.emit("message", {"text": f"Error: {e}"})
            break


@app.route('/')
def index():
    return render_template('index.html')


@socketio.on('join')
def handle_join(data):
    global chat_socket, alive, username, groupname

    try:
        username = data.get('username', '').strip()
        groupname = data.get('groupname', '').strip()

        if not username or not groupname:
            socketio.emit("message", {"text": "⚠️ Please enter both username and group name."})
            return

        # Create and connect socket
        chat_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        chat_socket.connect(('127.0.0.1', 8000))
        alive = True  # ✅ mark as connected

        print(f"[JOIN] Connecting to server... username={username}, group={groupname}")

        # Step 1: send username
        chat_socket.send(username.encode())
        msg = chat_socket.recv(1024).decode("utf-8")
        print(f"[SERVER REPLY] {msg}")

        # Step 2: handle group name
        if msg == "/sendGroupname":
            chat_socket.send(groupname.encode())
            response = chat_socket.recv(1024).decode("utf-8")
            print(f"[SERVER FINAL RESPONSE] {response}")
        else:
            response = msg

        # Step 3: interpret server response
        if response == "/adminReady":
            socketio.emit("message", {"text": f"✅ You created group '{groupname}' and are now admin."})
            threading.Thread(target=listen_to_server, args=(chat_socket,), daemon=True).start()

        elif response == "/ready":
            socketio.emit("message", {"text": f"✅ Joined existing group '{groupname}' successfully."})
            threading.Thread(target=listen_to_server, args=(chat_socket,), daemon=True).start()

        elif response == "/wait":
            socketio.emit("message", {"text": "🕓 Join request pending admin approval."})
            alive = False  # not active yet

        else:
            socketio.emit("message", {"text": f"⚠️ Unexpected server response: {response}"})
            alive = False

    except ConnectionRefusedError:
        socketio.emit("message", {"text": "❌ Could not connect to chat server at 127.0.0.1:8000."})
        alive = False
        chat_socket = None

    except Exception as e:
        socketio.emit("message", {"text": f"❌ Join failed: {e}"})
        print(f"[ERROR] during join: {e}")
        alive = False
        chat_socket = None

import time

@socketio.on('send_message')
def handle_send_message(data):
    global chat_socket
    msg = data['text'].strip()
    print(f"[DEBUG] Got message from web: {msg}")

    if not msg or chat_socket is None:
        socketio.emit("message", {"text": "⚠️ Not connected to the chat server yet."})
        return

    try:
        # Step 1️⃣ — Tell the server you're about to send a message
        chat_socket.sendall(b"/messageSend")
        print("[DEBUG] Sent /messageSend command to server")

        # Step 2️⃣ — Wait a short delay to let server send ACK
        time.sleep(0.1)

        # Step 3️⃣ — Non-blocking ACK check
        chat_socket.setblocking(False)
        ack = b""
        try:
            ack = chat_socket.recv(1024)
        except BlockingIOError:
            pass
        chat_socket.setblocking(True)

        ack_text = ack.decode("utf-8").strip() if ack else None
        print(f"[DEBUG] Received ACK from server: {ack_text}")

        # Step 4️⃣ — If ACK is OK, send the actual message
        if ack_text == "/messageSend":
            chat_socket.sendall(msg.encode())
            print(f"[DEBUG] Sent actual message to server: {msg}")
            socketio.emit("message", {"text": f"You: {msg}"})
        else:
            print("[WARN] ACK missing, but sending anyway (fallback mode)")
            chat_socket.sendall(msg.encode())
            socketio.emit("message", {"text": f"You: {msg} (unconfirmed)"})

    except Exception as e:
        print(f"[ERROR] while sending: {e}")
        socketio.emit("message", {"text": f"Error sending: {e}"})

if __name__ == '__main__':
    print("🚀 PyConChat Web running at http://localhost:5000")
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

