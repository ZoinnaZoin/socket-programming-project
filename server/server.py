import socket
import threading

HOST = "0.0.0.0"
PORT = 5555

clients = {}
clients_lock = threading.Lock()


def envoyer(conn, texte):
    try:
        conn.sendall((texte + "\n").encode())
    except:
        pass


def envoyer_a_tous(texte, sauf=None):
    with clients_lock:
        for pseudo in clients:
            if pseudo != sauf:
                envoyer(clients[pseudo], texte)


def gerer_client(conn, addr):
    pseudo = None

    envoyer(conn, "Choisis un pseudo :")
    data = conn.recv(1024)
    pseudo = data.decode().strip()

    if pseudo == "" or pseudo in clients:
        envoyer(conn, "Pseudo pris ou vide, deconnexion")
        conn.close()
        return

    with clients_lock:
        clients[pseudo] = conn

    print(pseudo, "vient de se connecter depuis", addr)
    envoyer(conn, "Ok tu es connecte en tant que " + pseudo)
    envoyer(conn, "Commandes : /all message  /msg pseudo message  /list  /quit")
    envoyer_a_tous(pseudo + " a rejoint le chat", sauf=pseudo)

    while True:
        data = conn.recv(4096)
        if not data:
            break

        msg = data.decode().strip()
        if msg == "":
            continue

        if msg == "/quit":
            break

        elif msg == "/list":
            if len(clients) == 0:
                envoyer(conn, "y a personne d'autre pour le moment")
            else:
                envoyer(conn, "Connectes : " + ", ".join(clients.keys()))

        elif msg.startswith("/msg "):
            morceaux = msg.split(" ", 2)
            if len(morceaux) < 3:
                envoyer(conn, "faut faire /msg pseudo message")
                continue

            dest = morceaux[1]
            contenu = morceaux[2]

            if dest not in clients:
                envoyer(conn, "connait pas ce pseudo: " + dest)
            else:
                envoyer(clients[dest], "(prive de " + pseudo + ") " + contenu)
                envoyer(conn, "(envoye a " + dest + ") " + contenu)

        else:
            if msg.startswith("/all "):
                contenu = msg[5:]
            else:
                contenu = msg
            envoyer_a_tous(pseudo + ": " + contenu, sauf=pseudo)
            envoyer(conn, "(groupe, vous): " + contenu)

    with clients_lock:
        if pseudo in clients:
            del clients[pseudo]
    envoyer_a_tous(pseudo + " a quitte le chat")
    print(pseudo, "s'est deconnecte")
    conn.close()


def main():
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind((HOST, PORT))
    serveur.listen()
    print("Serveur lance sur le port", PORT)

    while True:
        conn, addr = serveur.accept()
        t = threading.Thread(target=gerer_client, args=(conn, addr))
        t.daemon = True
        t.start()


main()
