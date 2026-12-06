# Chat TCP client/serveur

Application de chat en ligne de commande écrite en **Python**, avec un serveur et des clients qui communiquent en **TCP** grâce aux sockets. Le serveur gère plusieurs clients en même temps avec des threads, et les échanges se font avec un petit protocole en **JSON**.

Projet réalisé en binôme dans le cadre d'un cours de réseaux informatiques, avec [@222-maker](https://github.com/222-maker).

## Fonctionnalités

- Connexion avec un pseudo unique
- Messages privés entre utilisateurs
- Salons de discussion : création, entrée, envoi de messages
- Liste des personnes connectées et des salons existants
- Notifications quand quelqu'un rejoint ou quitte le chat

## Structure

| Fichier | Rôle |
|---|---|
| `server/server.py` | Serveur TCP multi-clients (un thread par client) |
| `client/client.py` | Client en ligne de commande (un thread pour la réception des messages) |

## Lancer le projet

Prérequis : Python 3, aucune bibliothèque externe.

Démarrer le serveur (port 5555) :

```bash
python server/server.py
```

Dans un autre terminal, lancer un client :

```bash
python client/client.py --host 127.0.0.1 --port 5555
```

Ouvre plusieurs clients pour discuter entre eux.

## Commandes du client

| Commande | Action |
|---|---|
| `/dm <pseudo> <texte>` | Envoyer un message privé |
| `/salon <salon> <texte>` | Envoyer un message dans un salon |
| `/new <salon>` | Créer un salon |
| `/join <salon>` | Rejoindre un salon |
| `/online` | Voir les personnes connectées |
| `/views` | Voir les salons existants |
| `/help` | Afficher l'aide |
| `/out` | Quitter le chat |

## Protocole

Chaque message est un objet JSON envoyé sur une ligne (terminé par `\n`). Exemples de types : `LOGIN`, `PRIVATE_MSG`, `GROUP_CREATE`, `GROUP_JOIN`, `GROUP_MSG`, `LIST_USERS`, `LIST_GROUPS`, `LOGOUT`. Le serveur répond avec `OK`, `ERROR`, `INFO`, `INCOMING_MSG`, `USER_LIST` ou `GROUP_LIST`.
