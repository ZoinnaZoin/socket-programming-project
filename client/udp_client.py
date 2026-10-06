import socket
import threading

server_name = "127.0.0.1"
server_port = 5556


def ecouter_le_serveur(sock):
    while True:
        data, adresse_serveur = sock.recvfrom(2048)
        print(data.decode().strip())


client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

thread = threading.Thread(target=ecouter_le_serveur, args=(client_socket,))
thread.daemon = True
thread.start()

pseudo = input("entre ton pseudo : ").strip()
if pseudo == "":
    print("pseudo invalide")
    client_socket.close()
    raise SystemExit

client_socket.sendto(("/register " + pseudo).encode(), (server_name, server_port))

print("c'est parti, tape tes messages (/quit, /list, /msg pseudo message)")

while True:
    try:
        message = input()
    except (EOFError, KeyboardInterrupt):
        message = "/quit"

    if message == "":
        continue

    client_socket.sendto(message.encode(), (server_name, server_port))

    if message == "/quit":
        break

client_socket.close()
