import argparse
import json
import shutil
import socket
import sys
import threading

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000

HELP = """Commandes simples :
  /dm <pseudo> <texte>       envoyer un message privé
  /salon <salon> <texte>     envoyer un message dans le salon
  /online                    voir les personnes connectées
  /views                     voir les salons existants
  /new <salon>               créer un salon
  /join <salon>              rejoindre un salon
  /quit                      quitter le chat
  /out                       quitte aussi le chat"""

print_lock = threading.Lock()
state = {"running": True, "closing": False}


def show(text, prompt=True):
    with print_lock:
        width = shutil.get_terminal_size((80, 20)).columns - 1
        print("\r" + " " * width + "\r" + text)
        if prompt:
            print("> ", end="", flush=True)


def format_message(msg, me):
    msg_type = msg.get("type")

    if msg_type == "INCOMING_MSG":
        sender = msg.get("from", "?")
        text = msg.get("text", "")
        room = msg.get("group") or msg.get("room")
        kind = msg.get("kind")

        if kind == "group" or room:
            who = "vous" if sender == me else sender
            return f"[#{room or '?'}] {who} : {text}"

        if sender == me:
            return f"[privé -> {msg.get('to', '?')}] {text}"
        return f"[privé] {sender} : {text}"

    if msg_type == "OK":
        return f"[ok] {msg.get('message', '')}"
    if msg_type == "ERROR":
        return f"[erreur] {msg.get('message', '')}"
    if msg_type == "INFO":
        return f"* {msg.get('message', '')}"

    if msg_type == "USER_LIST":
        users = msg.get("users", [])
        return f"Membres connectés ({len(users)}) : {', '.join(users) if users else 'aucun'}"

    if msg_type == "GROUP_LIST":
        groups = msg.get("groups", [])
        if not groups:
            return "Aucun salon pour le moment. Crée un salon avec /new <nom>."
        lines = ["Salons :"]
        for group in groups:
            members = ", ".join(group.get("members", [])) or "aucun membre"
            lines.append(f"  #{group.get('name')} : {members}")
        return "\n".join(lines)

    return None


def send(sock, obj):
    payload = json.dumps(obj, ensure_ascii=False) + "\n"
    sock.sendall(payload.encode("utf-8"))


def receive_loop(reader, me):
    try:
        for line in reader:
            cleaned = line.strip()
            if not cleaned:
                continue
            try:
                msg = json.loads(cleaned)
            except ValueError:
                continue

            text = format_message(msg, me)
            if text:
                show(text)
    except (OSError, ValueError):
        pass
    finally:
        if not state["closing"]:
            show("Connexion au serveur perdue. Appuyez sur Entrée pour quitter.", prompt=False)
        state["running"] = False


def login(sock, reader):
    while True:
        name = input("Pseudo : ").strip()
        if not name:
            continue

        send(sock, {"type": "LOGIN", "username": name})
        line = reader.readline()
        if not line:
            raise ConnectionError("Le serveur a fermé la connexion.")

        msg = json.loads(line)
        if msg.get("type") == "OK":
            print(f"[ok] {msg.get('message', '')}")
            return name

        print(f"[erreur] {msg.get('message', '')}")


def handle_input(sock, line):
    if not line.startswith("/"):
        show("Commande attendue. Tape /help pour voir la liste.")
        return True

    parts = line.split(maxsplit=2)
    cmd = parts[0].lower()
    arg1 = parts[1] if len(parts) > 1 else None
    arg2 = parts[2] if len(parts) > 2 else None

    if cmd in {"/quit", "/out"}:
        return False

    if cmd in {"/help", "/aide"}:
        show(HELP)
        return True

    if cmd in {"/online", "/who", "/users"}:
        send(sock, {"type": "LIST_USERS"})
        return True

    if cmd in {"/views", "/rooms", "/groups"}:
        send(sock, {"type": "LIST_GROUPS"})
        return True

    if cmd in {"/dm", "/msg", "/message"}:
        if not arg1 or not arg2:
            show("Usage : /dm <pseudo> <message>")
        else:
            send(sock, {"type": "PRIVATE_MSG", "to": arg1, "text": arg2})
        return True

    if cmd in {"/salon", "/group", "/room", "/envoyer", "/cast"}:
        if not arg1 or not arg2:
            show("Usage : /salon <salon> <message>")
        else:
            send(sock, {"type": "GROUP_MSG", "group": arg1, "text": arg2})
        return True

    if cmd in {"/new", "/create", "/creer"}:
        if not arg1:
            show("Usage : /new <salon>")
        else:
            send(sock, {"type": "GROUP_CREATE", "group": arg1})
        return True

    if cmd in {"/join", "/rejoindre"}:
        if not arg1:
            show("Usage : /join <salon>")
        else:
            send(sock, {"type": "GROUP_JOIN", "group": arg1})
        return True

    show(f"Commande inconnue : {cmd}. Tape /help.")
    return True


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except AttributeError:
            pass

    parser = argparse.ArgumentParser(description="Client de chat TCP")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args()

    try:
        sock = socket.create_connection((args.host, args.port), timeout=5)
    except OSError as exc:
        print(f"Impossible de se connecter à {args.host}:{args.port} : {exc}")
        return 1

    sock.settimeout(None)
    reader = sock.makefile("r", encoding="utf-8", newline="\n")

    try:
        me = login(sock, reader)
    except (ConnectionError, OSError, ValueError, EOFError, KeyboardInterrupt) as exc:
        print(f"\nConnexion impossible : {exc}" if str(exc) else "\nAu revoir.")
        sock.close()
        return 1

    threading.Thread(target=receive_loop, args=(reader, me), daemon=True).start()
    print("Tape /help pour voir les commandes.")

    try:
        while state["running"]:
            try:
                line = input("> ")
            except (EOFError, KeyboardInterrupt):
                break

            if not state["running"]:
                break

            line = line.strip()
            if not line:
                continue

            try:
                if not handle_input(sock, line):
                    break
            except OSError:
                show("Connexion au serveur perdue.", prompt=False)
                break
    finally:
        state["closing"] = True
        try:
            send(sock, {"type": "LOGOUT"})
        except OSError:
            pass
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        sock.close()
        print("\nDéconnecté.")

    return 0


if __name__ == "__main__":
    sys.exit(main())