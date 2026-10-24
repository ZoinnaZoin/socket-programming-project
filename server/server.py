import json
import socket
import threading

HOST = "0.0.0.0"
PORT = 5555

clients = {}
groups = {}
clients_lock = threading.Lock()


class ClientSession:
    def __init__(self, conn):
        self.conn = conn
        self.write_lock = threading.Lock()


def envoyer(session, message):
    payload = (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        with session.write_lock:
            session.conn.sendall(payload)
    except OSError as exc:
        print("Echec d'envoi au client :", exc)
        return False
    return True


def envoyer_a_tous(message, sauf=None):
    with clients_lock:
        destinataires = [
            (pseudo, session)
            for pseudo, session in clients.items()
            if pseudo != sauf
        ]

    for _, session in destinataires:
        envoyer(session, message)


def champ_texte(message, champ):
    valeur = message.get(champ)
    if not isinstance(valeur, str) or not valeur.strip():
        return None
    return valeur.strip()


def traiter_commande(pseudo, session, message):
    type_message = message.get("type")

    if type_message == "LOGOUT":
        return False

    if type_message == "LIST_USERS":
        with clients_lock:
            users = sorted(clients)
        envoyer(session, {"type": "USER_LIST", "users": users})
        return True

    if type_message == "LIST_GROUPS":
        with clients_lock:
            group_list = [
                {"name": nom, "members": sorted(membres)}
                for nom, membres in sorted(groups.items())
            ]
        envoyer(session, {"type": "GROUP_LIST", "groups": group_list})
        return True

    if type_message == "PRIVATE_MSG":
        destinataire = champ_texte(message, "to")
        texte = champ_texte(message, "text")
        if destinataire is None or texte is None:
            envoyer(session, {"type": "ERROR", "message": "Destinataire et message requis."})
            return True

        with clients_lock:
            cible = clients.get(destinataire)
        if cible is None:
            envoyer(session, {"type": "ERROR", "message": "Utilisateur introuvable."})
            return True

        incoming = {
            "type": "INCOMING_MSG",
            "from": pseudo,
            "to": destinataire,
            "text": texte,
            "kind": "private",
        }
        if envoyer(cible, incoming):
            envoyer(session, incoming)
        else:
            envoyer(session, {"type": "ERROR", "message": "Utilisateur déconnecté."})
        return True

    if type_message == "GROUP_CREATE":
        nom = champ_texte(message, "group")
        if nom is None:
            envoyer(session, {"type": "ERROR", "message": "Nom de salon requis."})
            return True

        with clients_lock:
            if nom in groups:
                envoyer(session, {"type": "ERROR", "message": "Ce salon existe déjà."})
                return True
            groups[nom] = {pseudo}
        envoyer(session, {"type": "OK", "message": f"Salon #{nom} créé."})
        return True

    if type_message == "GROUP_JOIN":
        nom = champ_texte(message, "group")
        if nom is None:
            envoyer(session, {"type": "ERROR", "message": "Nom de salon requis."})
            return True

        with clients_lock:
            membres = groups.get(nom)
            if membres is None:
                envoyer(session, {"type": "ERROR", "message": "Salon introuvable."})
                return True
            membres.add(pseudo)
        envoyer(session, {"type": "OK", "message": f"Vous avez rejoint le salon #{nom}."})
        return True

    if type_message == "GROUP_MSG":
        nom = champ_texte(message, "group")
        texte = champ_texte(message, "text")
        if nom is None or texte is None:
            envoyer(session, {"type": "ERROR", "message": "Salon et message requis."})
            return True

        with clients_lock:
            membres = groups.get(nom)
            if membres is None:
                envoyer(session, {"type": "ERROR", "message": "Salon introuvable."})
                return True
            if pseudo not in membres:
                envoyer(session, {"type": "ERROR", "message": "Vous n'êtes pas membre de ce salon."})
                return True
            destinataires = [clients[nom_membre] for nom_membre in membres if nom_membre in clients]

        incoming = {
            "type": "INCOMING_MSG",
            "from": pseudo,
            "text": texte,
            "group": nom,
            "kind": "group",
        }
        for destinataire in destinataires:
            envoyer(destinataire, incoming)
        return True

    envoyer(session, {"type": "ERROR", "message": "Commande inconnue."})
    return True


def gerer_client(conn, addr):
    pseudo = None
    session = ClientSession(conn)

    try:
        with conn.makefile("r", encoding="utf-8", newline="\n") as reader:
            for line in reader:
                try:
                    message = json.loads(line)
                except json.JSONDecodeError:
                    envoyer(session, {"type": "ERROR", "message": "Message JSON invalide."})
                    continue

                if not isinstance(message, dict):
                    envoyer(session, {"type": "ERROR", "message": "Une commande JSON est requise."})
                    continue

                if pseudo is None:
                    if message.get("type") != "LOGIN":
                        envoyer(session, {"type": "ERROR", "message": "Connectez-vous d'abord."})
                        continue

                    nom = champ_texte(message, "username")
                    if nom is None:
                        envoyer(session, {"type": "ERROR", "message": "Pseudo invalide."})
                        continue

                    with clients_lock:
                        if nom in clients:
                            envoyer(session, {"type": "ERROR", "message": "Pseudo déjà utilisé."})
                            continue
                        clients[nom] = session
                    pseudo = nom
                    print(pseudo, "vient de se connecter depuis", addr)
                    envoyer(session, {"type": "OK", "message": f"Connecté en tant que {pseudo}."})
                    envoyer_a_tous(
                        {"type": "INFO", "message": f"{pseudo} a rejoint le chat."},
                        sauf=pseudo,
                    )
                    continue

                if not traiter_commande(pseudo, session, message):
                    break
    except OSError as exc:
        print("Connexion interrompue avec", addr, ":", exc)
    finally:
        if pseudo is not None:
            with clients_lock:
                if clients.get(pseudo) is session:
                    del clients[pseudo]
                    for membres in groups.values():
                        membres.discard(pseudo)
                    deconnecte = True
                else:
                    deconnecte = False
            if deconnecte:
                print(pseudo, "s'est deconnecte")
                envoyer_a_tous(
                    {"type": "INFO", "message": f"{pseudo} a quitté le chat."},
                    sauf=pseudo,
                )
        conn.close()


def main():
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind((HOST, PORT))
    serveur.listen()
    print("Serveur lance sur le port", PORT)

    while True:
        conn, addr = serveur.accept()
        thread = threading.Thread(target=gerer_client, args=(conn, addr), daemon=True)
        thread.start()


if __name__ == "__main__":
    main()
