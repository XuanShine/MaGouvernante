from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import func
from sqlalchemy.dialects import postgresql, sqlite
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide
from ma_gouvernante.services.personnes import Annuaire
from ma_gouvernante.workflow import ROLES_AFFECTABLES, Permission, RoleAcces, etapes_suivantes

CHAMPS_PROGRAMME = tuple(champ for champ in s.FicheProgramme.model_fields if champ != "chambre_id")


def _fiche_neuve(chambre: m.Chambre, jour: date) -> m.Fiche:
    return m.Fiche(hotel_id=chambre.hotel_id, chambre_id=chambre.id, jour=jour)


def lire_fiches(ctx: Contexte, chambres: Sequence[m.Chambre], jour: date) -> dict[int, m.Fiche]:
    """Une fiche par chambre. Celles qui n'existent pas encore sont neuves et ne sont pas enregistrées."""
    connues = ctx.db.exec(select(m.Fiche).where(m.Fiche.hotel_id == ctx.hotel.id, m.Fiche.jour == jour))
    par_chambre = {f.chambre_id: f for f in connues}
    return {c.id: par_chambre.get(c.id) or _fiche_neuve(c, jour) for c in chambres}


def verrouiller_fiches(ctx: Contexte, chambres: Sequence[m.Chambre], jour: date) -> dict[int, m.Fiche]:
    """Crée les fiches manquantes et les verrouille toutes jusqu'à la fin de la transaction.

    L'insertion passe en premier, même inutile : sous SQLite, c'est elle qui prend le verrou d'écriture.
    L'ordre des chambres est fixe pour que deux affectations croisées ne se bloquent pas l'une l'autre.
    """
    if not chambres:
        return {}
    ordonnees = sorted(chambres, key=lambda c: c.id)
    dialecte = postgresql if ctx.db.get_bind().dialect.name == "postgresql" else sqlite
    ctx.db.exec(
        dialecte.insert(m.Fiche)
        .values([_fiche_neuve(c, jour).model_dump(exclude={"id"}) for c in ordonnees])
        .on_conflict_do_nothing(index_elements=["chambre_id", "jour"])
    )
    fiches = ctx.db.exec(
        select(m.Fiche)
        .where(m.Fiche.jour == jour, m.Fiche.chambre_id.in_([c.id for c in ordonnees]))
        .order_by(m.Fiche.chambre_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {f.chambre_id: f for f in fiches}


def etat_chambre(chambre: m.Chambre, statut: m.StatutMenage) -> s.EtatChambre:
    prete = statut == m.StatutMenage.prete and not chambre.hors_service
    return s.EtatChambre.pret if prete else s.EtatChambre.non_pret


def presenter_fiches(ctx: Contexte, chambres: Sequence[m.Chambre], fiches: dict[int, m.Fiche]) -> list[s.Fiche]:
    personne = Annuaire(ctx.db, (i for f in fiches.values() for i in (f.affectee_a_id, f.controle_par_id)))
    incidents = dict(
        iter(
            ctx.db.exec(
                select(m.Incident.chambre_id, func.count())
                .where(m.Incident.hotel_id == ctx.hotel.id, m.Incident.statut.in_(m.INCIDENT_NON_CLOS))
                .group_by(m.Incident.chambre_id)
            )
        )
    )
    voit_client = Permission.client_voir in ctx.permissions
    return [
        s.Fiche(
            **fiches[c.id].model_dump(
                exclude={"id", "hotel_id", "affectee_a_id", "controle_par_id", "nom_client"},
            ),
            nom_client=fiches[c.id].nom_client if voit_client else None,
            etat=etat_chambre(c, fiches[c.id].statut),
            affectee_a=personne(fiches[c.id].affectee_a_id),
            controle_par=personne(fiches[c.id].controle_par_id),
            incidents_ouverts=incidents.get(c.id, 0),
        )
        for c in chambres
    ]


def presenter_fiche(ctx: Contexte, chambre: m.Chambre, fiche: m.Fiche) -> s.Fiche:
    return presenter_fiches(ctx, [chambre], {chambre.id: fiche})[0]


def verifier_programme_modifiable(ctx: Contexte) -> None:
    if ctx.hotel.programme_pilote and ctx.role != RoleAcces.pms:
        raise Erreur(CodeErreur.programme_pilote, "Le programme vient du logiciel de réception et se modifie là-bas")


def appliquer_programme(fiche: m.Fiche, valeurs: dict, source: m.SourceProgramme) -> list[str]:
    """Reporte des champs de programme sur la fiche. Renvoie ceux qui ont réellement changé."""
    changes = [champ for champ, valeur in valeurs.items() if getattr(fiche, champ) != valeur]
    for champ in changes:
        setattr(fiche, champ, valeurs[champ])
    if changes:
        fiche.source = source
    return changes


def trouver_affectable(ctx: Contexte, utilisateur_id: int) -> m.Utilisateur:
    utilisateur = ctx.db.exec(
        select(m.Utilisateur)
        .join(m.Membre, m.Membre.utilisateur_id == m.Utilisateur.id)
        .where(
            m.Membre.hotel_id == ctx.hotel.id,
            m.Membre.utilisateur_id == utilisateur_id,
            m.Membre.actif.is_(True),
            m.Membre.role.in_(ROLES_AFFECTABLES),
        )
    ).first()
    if utilisateur is None:
        raise champ_invalide("affectee_a_id", "Cette personne ne fait pas le ménage dans cet hôtel")
    return utilisateur


def affecter(ctx: Contexte, fiche: m.Fiche, utilisateur: m.Utilisateur | None) -> None:
    nouvel_id = utilisateur.id if utilisateur else None
    if fiche.affectee_a_id == nouvel_id:
        return
    fiche.affectee_a_id = nouvel_id
    ctx.journaliser(
        m.TypeEvenement.fiche_affectee,
        chambre_id=fiche.chambre_id,
        jour=fiche.jour,
        affectee_a_id=nouvel_id,
        nom=utilisateur.nom if utilisateur else None,
    )


def remettre_a_faire(fiche: m.Fiche, quand: datetime) -> None:
    fiche.statut = m.StatutMenage.a_faire
    fiche.statut_depuis = quand
    fiche.debut_le = fiche.fin_le = fiche.controle_le = fiche.controle_par_id = None


def changer_statut(
    ctx: Contexte, chambre: m.Chambre, fiche: m.Fiche, demande: s.Transition, *, via_pastille: bool, quand: datetime
) -> None:
    ancien, nouveau = fiche.statut, demande.vers
    if ancien == nouveau:
        return
    # Un travail fait hier hors-ligne s'enregistre même si la chambre a été bloquée ce matin.
    if chambre.hors_service and fiche.jour >= ctx.aujourd_hui():
        raise Erreur(CodeErreur.chambre_hors_service, f"La chambre {chambre.nom} est hors service")
    if demande.depuis is not None and demande.depuis != ancien:
        raise Erreur(
            CodeErreur.statut_inattendu,
            f"La chambre {chambre.nom} a changé de statut entre-temps",
            statut=ancien.value,
        )
    permises = etapes_suivantes(ctx.role, ancien, controle_obligatoire=ctx.hotel.controle_obligatoire).toutes
    if nouveau not in permises:
        raise Erreur(CodeErreur.transition_interdite, "Votre rôle ne permet pas ce changement de statut")

    match nouveau:
        case m.StatutMenage.en_cours:
            remettre_a_faire(fiche, quand)
            fiche.debut_le = quand
        case m.StatutMenage.a_controler:
            fiche.fin_le = quand
            fiche.controle_le = fiche.controle_par_id = None
        case m.StatutMenage.prete:
            fiche.fin_le = fiche.fin_le or quand
            # Une chambre finie sans contrôle n'est pas une chambre contrôlée.
            if ctx.role in (RoleAcces.admin, RoleAcces.gouvernante):
                fiche.controle_le = quand
                fiche.controle_par_id = ctx.acteur.utilisateur_id
        case _:
            remettre_a_faire(fiche, quand)
    fiche.statut = nouveau
    fiche.statut_depuis = quand

    ctx.journaliser(
        m.TypeEvenement.fiche_statut_change,
        chambre_id=chambre.id,
        jour=fiche.jour,
        effectue_le=quand,
        ancien=ancien.value,
        nouveau=nouveau.value,
        etat=etat_chambre(chambre, nouveau).value,
        commentaire=demande.commentaire,
        via_pastille=via_pastille,
    )
