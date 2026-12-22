"""Lecture des performances de recherche (API Search Console)."""

from datetime import date
from typing import Any, Literal

# Nom en français -> dimension Search Console.
DIMENSIONS = {"requete": "query", "page": "page", "pays": "country", "appareil": "device"}
Regroupement = Literal["requete", "page", "pays", "appareil"]


def _resume(rangee: dict[str, Any]) -> dict[str, float | int]:
    return {
        "clics": int(rangee.get("clicks", 0)),
        "impressions": int(rangee.get("impressions", 0)),
        "ctr": round(float(rangee.get("ctr", 0)), 4),
        "position": round(float(rangee.get("position", 0)), 1),
    }


def performance_recherche(
    service: Any,
    propriete: str,
    debut: date,
    fin: date,
    par: Regroupement = "requete",
    limite: int = 25,
) -> dict[str, Any]:
    """Totaux de la période, puis les meilleures lignes regroupées par requête, page, pays ou appareil."""
    periode = {"startDate": debut.isoformat(), "endDate": fin.isoformat()}
    analytics = service.searchanalytics()
    totaux = analytics.query(siteUrl=propriete, body=periode).execute().get("rows", [])
    detail = (
        analytics.query(siteUrl=propriete, body={**periode, "dimensions": [DIMENSIONS[par]], "rowLimit": limite})
        .execute()
        .get("rows", [])
    )
    return {
        "periode": {"debut": debut.isoformat(), "fin": fin.isoformat()},
        "totaux": _resume(totaux[0]) if totaux else _resume({}),
        "regroupement": par,
        "lignes": [{par: rangee["keys"][0], **_resume(rangee)} for rangee in detail],
    }
