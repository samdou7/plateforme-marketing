# Consignes pour ce dépôt

- Le code, les noms et les messages sont en français : Sam travaille en français (Québec).
- Architecture : un socle commun (`src/plateforme/socle`) et des modules indépendants (Campagnes, SEO) dans leur propre dossier. Un module lit les clients et sites du socle, il ne les copie jamais, et il a ses propres tables.
- La logique métier va dans des fonctions `services` qui reçoivent une session SQLAlchemy et rendent des dictionnaires. Les outils MCP de `serveur.py` restent de fines enveloppes.
- Les erreurs prévues (`Introuvable`, `DejaExistant`) donnent un message clair en français, transmis au modèle comme `ToolError`.
- Les tâches utilisent les quatre priorités : urgent, gain_rapide, chantier, finition.
- Les rapports destinés aux clients sont vouvoyés, sans logo, dans un style inspiré de samueldoucette.ca.
- Aucun identifiant ou secret dans le code, les tests ou les messages de commit.
- SDK MCP Python 2.x : la classe s'appelle `MCPServer` (`mcp.server.mcpserver`), plus `FastMCP`.
- Lancer `pytest` avant chaque commit.
