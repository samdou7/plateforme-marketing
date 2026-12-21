import pytest
from sqlalchemy.orm import Session

from plateforme.donnees_depart import creer_donnees_depart
from plateforme.socle import services
from plateforme.socle.modeles import Module, Priorite, StatutTache, TypeProjet


def test_donnees_depart_creent_fierpapa_et_freelance(session: Session) -> None:
    assert creer_donnees_depart(session) == ["Fierpapa", "Freelance"]

    clients = services.lister_clients(session)
    assert [c["nom"] for c in clients] == ["Fierpapa", "Freelance"]
    assert clients[0]["sites"] == ["fierpapa.ca"]
    assert clients[1]["modules"] == ["campagnes", "seo"]


def test_donnees_depart_sans_doublon(session: Session) -> None:
    creer_donnees_depart(session)
    assert creer_donnees_depart(session) == []
    assert len(services.lister_clients(session)) == 2


def test_client_en_double_refuse(session: Session) -> None:
    services.creer_client(session, "Fierpapa")
    with pytest.raises(services.DejaExistant):
        services.creer_client(session, "fierpapa")


def test_client_introuvable_liste_les_clients_existants(session: Session) -> None:
    services.creer_client(session, "Fierpapa")
    with pytest.raises(services.Introuvable, match="Fierpapa"):
        services.fiche_client(session, "Inconnu")


def test_domaine_normalise(session: Session) -> None:
    services.creer_client(session, "Freelance")
    site = services.ajouter_site(session, "Freelance", "https://SamuelDoucette.ca/")
    assert site["domaine"] == "samueldoucette.ca"


def test_taches_triees_par_priorite(session: Session) -> None:
    services.creer_client(session, "Fierpapa", {Module.SEO})
    projet = services.creer_projet(session, "Fierpapa", "Audit SEO initial", TypeProjet.SEO)
    services.ajouter_tache(session, projet["id"], "Ajouter les textes alternatifs", Priorite.FINITION)
    services.ajouter_tache(session, projet["id"], "Corriger les pages en erreur 404", Priorite.URGENT)
    services.ajouter_tache(session, projet["id"], "Réécrire les titres trop longs", Priorite.GAIN_RAPIDE)

    taches = services.lister_taches(session, "Fierpapa")
    assert [t["priorite"] for t in taches] == ["urgent", "gain_rapide", "finition"]


def test_tache_faite_disparait_de_la_liste(session: Session) -> None:
    services.creer_client(session, "Fierpapa")
    projet = services.creer_projet(session, "Fierpapa", "Audit", TypeProjet.SEO)
    tache = services.ajouter_tache(session, projet["id"], "Corriger les 404", Priorite.URGENT)

    services.changer_statut_tache(session, tache["id"], StatutTache.FAITE)

    assert services.lister_taches(session) == []
    assert len(services.lister_taches(session, inclure_faites=True)) == 1
    assert services.fiche_client(session, "Fierpapa")["projets"][0]["taches_ouvertes"] == 0
