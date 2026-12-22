"""Opérations des connecteurs partagés : trafic GA4 et recherche organique d'un site."""

from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from plateforme.connecteurs import ga4, search_console
from plateforme.socle.services import ConfigurationIncomplete, DonneeInvalide, site_par_domaine

# GA4 a les données de la veille ; Search Console a environ 3 jours de retard.
DECALAGE_GA4 = 1
DECALAGE_SEARCH_CONSOLE = 3


def periode(jours: int, decalage: int, aujourd_hui: date | None = None) -> tuple[date, date]:
    if not 1 <= jours <= 480:
        raise DonneeInvalide("La période doit être entre 1 et 480 jours.")
    fin = (aujourd_hui or date.today()) - timedelta(days=decalage)
    return fin - timedelta(days=jours - 1), fin


def trafic_site(
    session: Session, client_ga4: ga4.ClientGA4, domaine: str, jours: int = 28, aujourd_hui: date | None = None
) -> dict[str, Any]:
    site = site_par_domaine(session, domaine)
    if not site.id_propriete_ga4:
        raise ConfigurationIncomplete(f"L'ID de propriété GA4 de {site.domaine} n'est pas encore enregistré.")
    debut, fin = periode(jours, DECALAGE_GA4, aujourd_hui)
    return {"site": site.domaine, **ga4.trafic_par_canal(client_ga4, site.id_propriete_ga4, debut, fin)}


def recherche_organique(
    session: Session,
    service_search_console: Any,
    domaine: str,
    jours: int = 28,
    par: search_console.Regroupement = "requete",
    limite: int = 25,
    aujourd_hui: date | None = None,
) -> dict[str, Any]:
    site = site_par_domaine(session, domaine)
    if not site.propriete_search_console:
        raise ConfigurationIncomplete(f"La propriété Search Console de {site.domaine} n'est pas encore enregistrée.")
    debut, fin = periode(jours, DECALAGE_SEARCH_CONSOLE, aujourd_hui)
    return {
        "site": site.domaine,
        **search_console.performance_recherche(
            service_search_console, site.propriete_search_console, debut, fin, par, limite
        ),
    }
