from ma_gouvernante import modeles as m
from ma_gouvernante import schemas as s
from ma_gouvernante.contexte import Acteur, Contexte, dernier_pointage
from ma_gouvernante.regles import pointe_aujourd_hui


def presenter(pointage: m.Pointage, auteur: Acteur) -> s.Pointage:
    return s.Pointage(
        id=pointage.id,
        auteur=s.Personne(utilisateur_id=auteur.id, nom=auteur.nom),
        instant=pointage.instant,
        type=pointage.type,
    )


def pointer(ctx: Contexte, type_: m.TypePointage) -> m.Pointage:
    # Le verrou d'abord : deux appuis rapprochés ne doivent pas faire deux arrivées.
    ctx.verrouiller()
    dernier = dernier_pointage(ctx.db, ctx.acteur, ctx.hotel)
    if pointe_aujourd_hui(dernier, type_, ctx.hotel.fuseau_horaire):
        return dernier
    nouveau = m.Pointage(hotel_id=ctx.hotel.id, auteur_id=ctx.acteur.id, type=type_)
    ctx.db.add(nouveau)
    return nouveau
