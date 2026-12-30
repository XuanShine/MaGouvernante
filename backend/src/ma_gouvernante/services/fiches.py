from collections.abc import Collection, Iterable, Sequence
from datetime import date, datetime
from typing import Any

from sqlalchemy.orm import selectinload
from sqlmodel import select

from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Contexte
from ma_gouvernante.erreurs import CodeErreur, Erreur, champ_invalide, introuvable
from ma_gouvernante.regles import ROLES_AFFECTABLES, Permission, est_prete, statut_de
from ma_gouvernante.services import signalements
from ma_gouvernante.services.personnes import Annuaire

_PERMISSION_DU_CHAMP = {
    "type": Permission.fiches_gerer,
    "heure_depart": Permission.fiches_gerer,
    "heure_arrivee": Permission.fiches_gerer,
    "note": Permission.fiches_gerer,
    "affecte_ids": Permission.fiches_affecter,
    "parti": Permission.fiches_cocher,
    "ne_pas_deranger": Permission.fiches_cocher,
}


# ── Lire ──


def charger_fiches(ctx: Contexte, jour: date, chambre_ids: Collection[int] | None = None) -> dict[int, m.FicheMenage]:
    """Fiches du jour, par chambre. Pour les modifier ensuite, appeler `ctx.verrouiller()` avant."""
    requete = (
        select(m.FicheMenage)
        .where(m.FicheMenage.hotel_id == ctx.hotel.id, m.FicheMenage.jour == jour)
        .options(
            selectinload(m.FicheMenage.affectations),
            selectinload(m.FicheMenage.menages),
            selectinload(m.FicheMenage.verifications).selectinload(m.Verification.signalements),
        )
    )
    if chambre_ids is not None:
        requete = requete.where(m.FicheMenage.chambre_id.in_(chambre_ids))
    return {f.chambre_id: f for f in ctx.db.exec(requete)}


def trouver_fiche(ctx: Contexte, chambre: m.Chambre, jour: date) -> m.FicheMenage:
    fiche = charger_fiches(ctx, jour, [chambre.id]).get(chambre.id)
    if fiche is None:
        raise introuvable(f"Fiche de la chambre {chambre.nom}")
    return fiche


def presenter_fiches(ctx: Contexte, fiches: Sequence[m.FicheMenage]) -> list[s.FicheMenage]:
    personne = Annuaire(
        ctx.db,
        (
            i
            for f in fiches
            for i in (
                *(a.utilisateur_id for a in f.affectations),
                *(x.auteur_id for x in (*f.menages, *f.verifications)),
            )
        ),
    )
    presentees = []
    for fiche in fiches:
        statut = statut_de(fiche)
        presentees.append(
            s.FicheMenage(
                **fiche.model_dump(exclude={"hotel_id", "cree_le"}),
                affectes=sorted((personne(a.utilisateur_id) for a in fiche.affectations), key=lambda p: p.nom),
                statut=statut,
                prete=est_prete(statut),
                menages=[
                    s.Menage(id=x.id, auteur=personne(x.auteur_id), debut=x.debut, fin=x.fin) for x in fiche.menages
                ],
                verifications=[
                    s.Verification(
                        **v.model_dump(exclude={"fiche_id", "auteur_id"}),
                        auteur=personne(v.auteur_id),
                        signalement_ids=[x.id for x in v.signalements],
                    )
                    for v in fiche.verifications
                ],
            )
        )
    return presentees


def presenter_fiche(ctx: Contexte, fiche: m.FicheMenage) -> s.FicheMenage:
    return presenter_fiches(ctx, [fiche])[0]


# ── Préparer ──


def _journaliser(
    ctx: Contexte, action: m.ActionHistorique, fiche: m.FicheMenage, quand: datetime | None = None, **details: Any
) -> None:
    statut = statut_de(fiche)
    ctx.journaliser(
        action,
        chambre_id=fiche.chambre_id,
        fiche_id=fiche.id,
        quand=quand,
        jour=fiche.jour.isoformat(),
        statut=statut.value,
        prete=est_prete(statut),
        **details,
    )


def lire_affectables(ctx: Contexte) -> list[s.Affectable]:
    lignes = ctx.db.exec(
        select(m.Utilisateur.id, m.Utilisateur.nom, m.Membre.role)
        .join(m.Membre, m.Membre.utilisateur_id == m.Utilisateur.id)
        .where(m.Membre.hotel_id == ctx.hotel.id, m.Membre.actif.is_(True), m.Membre.role.in_(ROLES_AFFECTABLES))
        .order_by(m.Membre.role != m.RoleMembre.femme_de_menage, m.Utilisateur.nom)
    )
    return [s.Affectable(utilisateur_id=i, nom=nom, role=role) for i, nom, role in lignes]


def exiger_droits(ctx: Contexte, champs: Iterable[str]) -> None:
    ctx.exiger(*{_PERMISSION_DU_CHAMP[champ] for champ in champs})


def affecter(ctx: Contexte, fiche: m.FicheMenage, voulus: set[int]) -> None:
    actuels = {a.utilisateur_id for a in fiche.affectations}
    if voulus == actuels:
        return
    # Une personne déjà prévue peut avoir changé de rôle depuis : la garder n'est pas une erreur.
    if voulus - actuels - {a.utilisateur_id for a in lire_affectables(ctx)}:
        raise champ_invalide("affecte_ids", "Cette personne ne fait pas le ménage dans cet hôtel")
    fiche.affectations = [a for a in fiche.affectations if a.utilisateur_id in voulus] + [
        m.Affectation(utilisateur_id=i) for i in sorted(voulus - actuels)
    ]
    ctx.db.flush()
    personne = Annuaire(ctx.db, voulus)
    personnes = sorted((personne(i) for i in voulus), key=lambda p: p.nom)
    _journaliser(
        ctx,
        m.ActionHistorique.fiche_affectee,
        fiche,
        affecte_ids=[p.utilisateur_id for p in personnes],
        noms=[p.nom for p in personnes],
    )


def enregistrer(
    ctx: Contexte,
    chambre: m.Chambre,
    jour: date,
    fiche: m.FicheMenage | None,
    valeurs: dict[str, Any],
) -> m.FicheMenage:
    """Crée la fiche ou y reporte les champs reçus. Les droits de chaque champ sont déjà vérifiés."""
    nouvelle = fiche is None
    if nouvelle:
        if Permission.fiches_gerer not in ctx.permissions:
            raise introuvable(f"Fiche de la chambre {chambre.nom}")
        if "type" not in valeurs:
            raise champ_invalide("type", f"Choisissez ce qu'il y a à faire dans la chambre {chambre.nom}")
        fiche = m.FicheMenage(
            hotel_id=ctx.hotel.id,
            chambre_id=chambre.id,
            jour=jour,
            type=valeurs["type"],
            affectations=[],
            menages=[],
            verifications=[],
        )
        ctx.db.add(fiche)

    contenu = {champ: valeur for champ, valeur in valeurs.items() if champ != "affecte_ids"}
    if not nouvelle:
        contenu = {champ: valeur for champ, valeur in contenu.items() if getattr(fiche, champ) != valeur}
    for champ, valeur in contenu.items():
        setattr(fiche, champ, valeur)
    ctx.db.flush()

    if contenu:
        # Une note de réception peut nommer un client : l'historique dit qu'elle a changé, pas ce qu'elle dit.
        _journaliser(
            ctx,
            m.ActionHistorique.fiche_creee if nouvelle else m.ActionHistorique.fiche_modifiee,
            fiche,
            champs={champ: None if champ == "note" else valeur for champ, valeur in contenu.items()},
        )
    if "affecte_ids" in valeurs:
        affecter(ctx, fiche, set(valeurs["affecte_ids"]))
    return fiche


def supprimer(ctx: Contexte, chambre: m.Chambre, fiche: m.FicheMenage) -> None:
    if fiche.menages or fiche.verifications:
        raise Erreur(
            CodeErreur.fiche_commencee,
            f"La fiche de la chambre {chambre.nom} ne peut plus être supprimée : le ménage a commencé",
        )
    ctx.db.delete(fiche)
    ctx.journaliser(m.ActionHistorique.fiche_supprimee, chambre_id=chambre.id, jour=fiche.jour.isoformat())


# ── Faire et vérifier ──


def verifier_jour_venu(ctx: Contexte, jour: date) -> None:
    if jour > ctx.aujourd_hui():
        raise Erreur(CodeErreur.jour_a_venir, "Ce jour n'est pas encore arrivé")


def _mon_menage(ctx: Contexte, fiche: m.FicheMenage) -> m.Menage | None:
    """Le mien, en cours s'il y en a un, sinon le dernier."""
    miens = [x for x in fiche.menages if x.auteur_id == ctx.acteur.utilisateur_id]
    return next((x for x in miens if x.fin is None), miens[-1] if miens else None)


def commencer(ctx: Contexte, fiche: m.FicheMenage, quand: datetime) -> None:
    mien = _mon_menage(ctx, fiche)
    if mien and mien.fin is None:
        return
    fiche.menages.append(m.Menage(auteur_id=ctx.acteur.utilisateur_id, debut=quand))
    ctx.db.flush()
    _journaliser(ctx, m.ActionHistorique.menage_commence, fiche, quand)


def finir(ctx: Contexte, fiche: m.FicheMenage, quand: datetime) -> None:
    mien = _mon_menage(ctx, fiche)
    if mien is None:
        raise Erreur(CodeErreur.aucun_menage, "Vous n'avez pas commencé cette chambre")
    fin = max(quand, mien.debut)
    # Déjà fini, par une vérification : la vraie heure est celle de la personne, si elle est plus tôt.
    if mien.fin is None or fin < mien.fin:
        mien.fin = fin
        _journaliser(ctx, m.ActionHistorique.menage_fini, fiche, fin)


def annuler(ctx: Contexte, fiche: m.FicheMenage) -> None:
    mien = _mon_menage(ctx, fiche)
    if mien and mien.fin is None:
        fiche.menages.remove(mien)
        _journaliser(ctx, m.ActionHistorique.menage_annule, fiche)


def verifier(ctx: Contexte, fiche: m.FicheMenage, corps: s.VerificationCreation, quand: datetime) -> m.Verification:
    ouverts = [x for x in fiche.menages if x.fin is None and x.debut <= quand]
    personne = Annuaire(ctx.db, (x.auteur_id for x in ouverts))
    for menage in ouverts:
        menage.fin = quand
        auteur = personne(menage.auteur_id)
        _journaliser(ctx, m.ActionHistorique.menage_fini, fiche, quand, personne=auteur.nom if auteur else None)

    verification = m.Verification(auteur_id=ctx.acteur.utilisateur_id, cree_le=quand, pret=corps.pret, note=corps.note)
    fiche.verifications.append(verification)
    ctx.db.flush()
    _journaliser(ctx, m.ActionHistorique.verification_faite, fiche, quand, pret=corps.pret, note=corps.note)
    for joint in corps.signalements:
        signalements.creer(ctx, joint, chambre_id=fiche.chambre_id, quand=quand, verification=verification)
    ctx.db.refresh(verification, ["signalements"])
    return verification
