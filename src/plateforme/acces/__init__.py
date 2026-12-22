"""Connexion sécurisée à l'outil.

Le serveur est son propre serveur d'autorisation OAuth pour Claude et ChatGPT, et il
délègue la connexion à Google : seul le compte Google autorisé (celui de Sam) peut entrer.
Cette même connexion fournit le jeton qui permet de lire GA4 et Search Console.
"""
