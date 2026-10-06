from socket import *
import threading

serverName = "127.0.0.1"  # ip du serveur, a changer si c'est pas en local
serverPort = 5556


def ecouter_le_serveur(sock):
    # meme principe que pour le client tcp, un thread a part pour
    # recevoir en continu pendant qu'on tape nos messages
    while True:
        data, adresse_serveur = sock.recvfrom(2048)
        print(data.decode().strip())


clientSocket = socket(AF_INET, SOCK_DGRAM)

thread = threading.Thread(target=ecouter_le_serveur, args=(clientSocket,))
thread.daemon = True
thread.start()

pseudo = input("entre ton pseudo : ").strip()
if pseudo == "":
    print("pseudo invalide")
    exit()

# en udp y a pas de connect() qui etablit vraiment une connexion,
# du coup on doit remettre l'adresse du serveur a chaque envoi
clientSocket.sendto(("/register " + pseudo).encode(), (serverName, serverPort))

print("c'est parti, tape tes messages (/quit, /list, /msg pseudo message)")

while True:
    try:
        message = input()
    except (EOFError, KeyboardInterrupt):
        message = "/quit"

    if message == "":
        continue

    clientSocket.sendto(message.encode(), (serverName, serverPort))

    if message == "/quit":
        break

clientSocket.close()
