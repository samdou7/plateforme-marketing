# Image pour Cloud Run. Ne pas déployer avant l'ajout de la connexion OAuth (voir README).
FROM python:3.13-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

# Cloud Run fournit le port dans $PORT ; le serveur doit écouter sur toutes les interfaces.
ENV PLATEFORME_HOTE=0.0.0.0
CMD ["sh", "-c", "PLATEFORME_PORT=${PORT:-8080} plateforme-serveur"]
