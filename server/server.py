import socket
import threading

HOST = "0.0.0.0"
PORT = 5555

# dico qui garde tous les gens connectés : pseudo -> socket
# obligé de mettre un lock parce que plusieurs threads vont toucher
# a ce dico en meme temps, sinon ça plante ou ça fait n'importe quoi
clients = {}
clients_lock = threading.Lock()


def envoyer(conn, texte):
    # petite fonction pour pas repeter 15 fois le encode/sendall partout
    # le try/except c'est au cas ou le client s'est deco entre temps
    try:
        conn.sendall((texte + "\n").encode())
    except:
        pass


def envoyer_a_tous(texte, sauf=None):
    # pour le chat de groupe, on boucle sur tout le monde
    with clients_lock:
        for pseudo in clients:
            if pseudo != sauf:
                envoyer(clients[pseudo], texte)


def gerer_client(conn, addr):
    # cette fonction tourne dans un thread different pour CHAQUE client
    # connecté, comme ça ils peuvent tous parler en meme temps

    pseudo = None

    # 1) on demande le pseudo avant de commencer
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

    # 2) boucle principale, on reste ici tant que le client envoie des trucs
    while True:
        data = conn.recv(4096)
        if not data:
            # ça veut dire que le client a coupe la connexion brutalement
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
            # format attendu : /msg destinataire le message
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
            # sinon par defaut c'est un message pour tout le groupe
            # (que ce soit avec /all ou juste tape normalement)
            if msg.startswith("/all "):
                contenu = msg[5:]
            else:
                contenu = msg
            envoyer_a_tous(pseudo + ": " + contenu, sauf=pseudo)
            envoyer(conn, "(groupe, vous): " + contenu)

    # 3) le client s'en va, faut le retirer de la liste et prevenir les autres
    with clients_lock:
        if pseudo in clients:
            del clients[pseudo]
    envoyer_a_tous(pseudo + " a quitte le chat")
    print(pseudo, "s'est deconnecte")
    conn.close()


def main():
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # ca evite l'erreur "address already in use" quand on relance vite le script
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind((HOST, PORT))
    serveur.listen()
    print("Serveur lance sur le port", PORT)

    while True:
        # accept() bloque tant qu'il y a personne qui essaie de se connecter
        conn, addr = serveur.accept()
        # on cree un nouveau thread pour ce client et on continue direct
        # a attendre le prochain, sinon un seul client a la fois pourrait parler
        t = threading.Thread(target=gerer_client, args=(conn, addr))
        t.daemon = True
        t.start()


main()
