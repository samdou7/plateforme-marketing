from datetime import date
from typing import Any

import pytest
from google.analytics.data_v1beta.types import RunReportRequest, RunReportResponse
from sqlalchemy.orm import Session

from plateforme.connecteurs import services as connecteurs
from plateforme.donnees_depart import creer_donnees_depart
from plateforme.socle import services

AUJOURD_HUI = date(2026, 12, 22)


class FauxGA4:
    def __init__(self) -> None:
        self.requete: RunReportRequest | None = None

    def run_report(self, request: RunReportRequest) -> RunReportResponse:
        self.requete = request

        def rangee(canal: str | None, *valeurs: str) -> dict[str, Any]:
            r: dict[str, Any] = {"metric_values": [{"value": v} for v in valeurs]}
            if canal:
                r["dimension_values"] = [{"value": canal}]
            return r

        return RunReportResponse(
            rows=[
                rangee("Organic Search", "120", "100", "0.61", "4", "0"),
                rangee("Direct", "30", "28", "0.5", "1", "0"),
            ],
            totals=[rangee(None, "150", "125", "0.588", "5", "0")],
        )


class FauxSearchConsole:
    """Imite service.searchanalytics().query(...).execute()."""

    def __init__(self) -> None:
        self.appels: list[dict[str, Any]] = []

    def searchanalytics(self) -> "FauxSearchConsole":
        return self

    def query(self, siteUrl: str, body: dict[str, Any]) -> "FauxSearchConsole":
        self.appels.append({"siteUrl": siteUrl, **body})
        return self

    def execute(self) -> dict[str, Any]:
        if "dimensions" not in self.appels[-1]:
            return {"rows": [{"clicks": 80, "impressions": 4000, "ctr": 0.02, "position": 14.26}]}
        return {"rows": [{"keys": ["papa fier"], "clicks": 30, "impressions": 500, "ctr": 0.06, "position": 3.04}]}


def test_trafic_par_canal(session: Session) -> None:
    creer_donnees_depart(session)
    faux = FauxGA4()

    resultat = connecteurs.trafic_site(session, faux, "fierpapa.ca", jours=28, aujourd_hui=AUJOURD_HUI)

    assert faux.requete.property == "properties/363001133"
    assert resultat["periode"] == {"debut": "2026-11-24", "fin": "2026-12-21"}
    assert resultat["totaux"]["sessions"] == 150
    assert resultat["totaux"]["taux_engagement"] == 0.588
    assert resultat["par_canal"][0] == {
        "canal": "Organic Search",
        "sessions": 120,
        "utilisateurs": 100,
        "taux_engagement": 0.61,
        "conversions": 4,
        "revenus": 0,
    }


def test_recherche_organique_par_requete(session: Session) -> None:
    creer_donnees_depart(session)
    faux = FauxSearchConsole()

    resultat = connecteurs.recherche_organique(
        session, faux, "samueldoucette.ca", jours=7, aujourd_hui=AUJOURD_HUI
    )

    assert faux.appels[0]["siteUrl"] == "sc-domain:samueldoucette.ca"
    assert faux.appels[1]["dimensions"] == ["query"]
    assert resultat["periode"] == {"debut": "2026-12-13", "fin": "2026-12-19"}
    assert resultat["totaux"] == {"clics": 80, "impressions": 4000, "ctr": 0.02, "position": 14.3}
    assert resultat["lignes"] == [{"requete": "papa fier", "clics": 30, "impressions": 500, "ctr": 0.06, "position": 3.0}]


def test_site_sans_ga4_donne_un_message_clair(session: Session) -> None:
    services.creer_client(session, "Nouveau")
    services.ajouter_site(session, "Nouveau", "exemple.ca")
    with pytest.raises(services.ConfigurationIncomplete, match="exemple.ca"):
        connecteurs.trafic_site(session, FauxGA4(), "exemple.ca")


def test_id_ga4_invalide_refuse(session: Session) -> None:
    creer_donnees_depart(session)
    with pytest.raises(services.DonneeInvalide, match="nombre"):
        services.configurer_site_google(session, "fierpapa.ca", "G-ABC123")


def test_periode_bornee() -> None:
    with pytest.raises(services.DonneeInvalide):
        connecteurs.periode(0, 1)
