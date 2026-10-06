from socket import *

serverPort = 5556  # port different de la version TCP pour pas que ca rentre en conflit
serverSocket = socket(AF_INET, SOCK_DGRAM)
serverSocket.bind(('', serverPort))

print("serveur udp lance sur le port", serverPort)

# comme UDP c'est sans connexion, y a pas de "accept()" qui nous donne
# un socket par client. du coup faut se debrouiller nous meme pour
# retenir qui est qui -> un dico pseudo -> (ip, port)
clients = {}


def envoyer(texte, adresse):
    serverSocket.sendto(texte.encode(), adresse)


def envoyer_a_tous(texte, sauf_pseudo=None):
    # pas de vrai "broadcast" en udp comme le ferait un thread en tcp,
    # on est obliges de boucler et d'envoyer a chacun un par un
    for pseudo in clients:
        if pseudo != sauf_pseudo:
            envoyer(texte, clients[pseudo])


def trouver_pseudo(adresse):
    # on cherche dans le dico qui correspond a cette adresse (ip, port)
    # note: c'est pas hyper optimise mais pour un petit chat ca suffit largement
    for pseudo in clients:
        if clients[pseudo] == adresse:
            return pseudo
    return None


while True:
    # recvfrom renvoie le message ET l'adresse de celui qui l'a envoye
    # (obligatoire en udp puisqu'il y a pas de connexion permanente)
    data, clientAddress = serverSocket.recvfrom(2048)
    msg = data.decode().strip()

    if msg == "":
        continue

    if msg.startswith("/register "):
        pseudo = msg[len("/register "):].strip()

        if pseudo == "" or pseudo in clients:
            envoyer("pseudo invalide ou deja pris", clientAddress)
            continue

        clients[pseudo] = clientAddress
        print(pseudo, "enregistre depuis", clientAddress)
        envoyer("enregistre en tant que " + pseudo, clientAddress)
        envoyer_a_tous(pseudo + " a rejoint le chat", sauf_pseudo=pseudo)
        continue

    # pour tous les autres messages il faut deja etre enregistre
    pseudo = trouver_pseudo(clientAddress)
    if pseudo is None:
        envoyer("fais d'abord /register ton_pseudo", clientAddress)
        continue

    if msg == "/quit":
        del clients[pseudo]
        envoyer_a_tous(pseudo + " a quitte le chat")
        print(pseudo, "deconnecte")

    elif msg == "/list":
        if len(clients) == 0:
            envoyer("y a personne d'autre", clientAddress)
        else:
            envoyer("connectes : " + ", ".join(clients.keys()), clientAddress)

    elif msg.startswith("/msg "):
        morceaux = msg.split(" ", 2)
        if len(morceaux) < 3:
            envoyer("faut faire /msg pseudo message", clientAddress)
            continue

        dest = morceaux[1]
        contenu = morceaux[2]

        if dest not in clients:
            envoyer("connait pas ce pseudo : " + dest, clientAddress)
        else:
            envoyer("(prive de " + pseudo + ") " + contenu, clients[dest])
            envoyer("(envoye a " + dest + ") " + contenu, clientAddress)

    else:
        if msg.startswith("/all "):
            contenu = msg[5:]
        else:
            contenu = msg
        envoyer_a_tous(pseudo + ": " + contenu, sauf_pseudo=pseudo)
