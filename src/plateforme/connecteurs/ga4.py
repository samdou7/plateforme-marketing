"""Lecture des rapports GA4 (Data API)."""

from datetime import date
from typing import Any, Protocol

from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    MetricAggregation,
    OrderBy,
    RunReportRequest,
    RunReportResponse,
)

# Nom GA4 -> nom en français dans les résultats.
METRIQUES = {
    "sessions": "sessions",
    "totalUsers": "utilisateurs",
    "engagementRate": "taux_engagement",
    "keyEvents": "conversions",
    "totalRevenue": "revenus",
}


class ClientGA4(Protocol):
    def run_report(self, request: RunReportRequest) -> RunReportResponse: ...


def _nombre(valeur: str) -> float | int:
    nombre = float(valeur or 0)
    return int(nombre) if nombre.is_integer() else round(nombre, 4)


def _ligne(valeurs: list[Any]) -> dict[str, float | int]:
    return {nom: _nombre(v.value) for nom, v in zip(METRIQUES.values(), valeurs)}


def trafic_par_canal(client: ClientGA4, id_propriete: str, debut: date, fin: date) -> dict[str, Any]:
    """Sessions, utilisateurs, engagement, conversions et revenus par canal, avec les totaux."""
    reponse = client.run_report(
        RunReportRequest(
            property=f"properties/{id_propriete}",
            date_ranges=[DateRange(start_date=debut.isoformat(), end_date=fin.isoformat())],
            dimensions=[Dimension(name="sessionDefaultChannelGroup")],
            metrics=[Metric(name=nom) for nom in METRIQUES],
            metric_aggregations=[MetricAggregation.TOTAL],
            order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="sessions"), desc=True)],
        )
    )
    return {
        "periode": {"debut": debut.isoformat(), "fin": fin.isoformat()},
        "totaux": _ligne(list(reponse.totals[0].metric_values)) if reponse.totals else {},
        "par_canal": [
            {"canal": rangee.dimension_values[0].value, **_ligne(list(rangee.metric_values))}
            for rangee in reponse.rows
        ],
    }
