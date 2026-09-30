"""
Client de chat TCP : chat privé + chat de groupe (Python, sockets, threads).

Un thread écoute le serveur et affiche les messages reçus pendant que le
thread principal lit la saisie de l'utilisateur : on peut donc envoyer et
recevoir en même temps.

Utilisation : python client.py [--host 127.0.0.1] [--port 5000]
"""

import argparse
import json
import shutil
import socket
import sys
import threading

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 5000

HELP = """Commandes disponibles :
  /users                     liste des utilisateurs connectés
  /msg <pseudo> <texte>      message privé
  /groups                    liste des groupes et de leurs membres
  /create <groupe>           créer un groupe (vous en devenez membre)
  /join <groupe>             rejoindre un groupe
  /leave <groupe>            quitter un groupe
  /group <groupe> <texte>    envoyer un message à un groupe
  /help                      afficher cette aide
  /quit                      quitter"""

print_lock = threading.Lock()
state = {"running": True, "closing": False}


# --- Affichage ----------------------------------------------------------------
def show(text, prompt=True):
    """Affiche un texte sans casser la ligne de saisie en cours."""
    with print_lock:
        width = shutil.get_terminal_size((80, 20)).columns - 1
        print("\r" + " " * width + "\r" + text)
        if prompt:
            print("> ", end="", flush=True)


def format_message(msg, me):
    """Transforme un message du serveur en texte lisible (ou None)."""
    mtype = msg.get("type")

    if mtype == "INCOMING_MSG":
        sender = msg.get("from", "?")
        text = msg.get("text", "")
        if msg.get("kind") == "group":
            who = "vous" if sender == me else sender
            return f"[#{msg.get('group', '?')}] {who} : {text}"
        if sender == me:
            return f"[privé -> {msg.get('to', '?')}] {text}"
        return f"[privé] {sender} : {text}"

    if mtype == "OK":
        return f"[ok] {msg.get('message', '')}"
    if mtype == "ERROR":
        return f"[erreur] {msg.get('message', '')}"
    if mtype == "INFO":
        return f"* {msg.get('message', '')}"

    if mtype == "USER_LIST":
        users = msg.get("users", [])
        return f"Utilisateurs connectés ({len(users)}) : " + ", ".join(users)

    if mtype == "GROUP_LIST":
        groups = msg.get("groups", [])
        if not groups:
            return "Aucun groupe pour le moment. Créez-en un avec /create <groupe>."
        lines = ["Groupes :"]
        for g in groups:
            lines.append(f"  #{g.get('name')} : {', '.join(g.get('members', []))}")
        return "\n".join(lines)

    return None


# --- Réseau -------------------------------------------------------------------
def send(sock, obj):
    sock.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))


def receive_loop(reader, me):
    """Thread d'écoute : affiche tout ce que le serveur envoie."""
    try:
        for line in reader:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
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
    """Demande un pseudo jusqu'à ce que le serveur l'accepte."""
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


# --- Commandes de l'utilisateur ----------------------------------------------
def handle_input(sock, line):
    """Traite une ligne saisie. Retourne False pour quitter."""
    if not line.startswith("/"):
        show("Commande attendue (ex. /msg, /group). Tapez /help.")
        return True

    parts = line.split(maxsplit=2)
    cmd = parts[0].lower()
    arg1 = parts[1] if len(parts) > 1 else None
    arg2 = parts[2] if len(parts) > 2 else None

    if cmd == "/quit":
        return False
    if cmd == "/help":
        show(HELP)
    elif cmd == "/users":
        send(sock, {"type": "LIST_USERS"})
    elif cmd == "/groups":
        send(sock, {"type": "LIST_GROUPS"})
    elif cmd == "/msg":
        if not arg1 or not arg2:
            show("Usage : /msg <pseudo> <texte>")
        else:
            send(sock, {"type": "PRIVATE_MSG", "to": arg1, "text": arg2})
    elif cmd == "/create":
        if not arg1:
            show("Usage : /create <groupe>")
        else:
            send(sock, {"type": "GROUP_CREATE", "group": arg1})
    elif cmd == "/join":
        if not arg1:
            show("Usage : /join <groupe>")
        else:
            send(sock, {"type": "GROUP_JOIN", "group": arg1})
    elif cmd == "/leave":
        if not arg1:
            show("Usage : /leave <groupe>")
        else:
            send(sock, {"type": "GROUP_LEAVE", "group": arg1})
    elif cmd == "/group":
        if not arg1 or not arg2:
            show("Usage : /group <groupe> <texte>")
        else:
            send(sock, {"type": "GROUP_MSG", "group": arg1, "text": arg2})
    else:
        show(f"Commande inconnue : {cmd}. Tapez /help.")
    return True


def main():
    # Évite les plantages d'affichage dans les consoles Windows (accents, etc.)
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
    print("Tapez /help pour la liste des commandes.")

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