"""Évolution des comptes : un scénario, une transformation (personnel → pro, pro → équipe, équipe → entreprise, rattachement, promotion)."""
from django.test import TestCase

from comptes.erreurs import TransformationNonAutoriseeError, TransformationRefuseeError
from comptes.models import EvenementCompte, ProfilProfessionnel
from comptes.transformations import (
    EquipeVersEntreprise,
    PersonnelVersProfessionnel,
    ProfessionnelVersEquipe,
    PromotionAdministrateur,
    RattachementOrganisation,
)
from comptes.transformations.personnel_pro import (
    PERIMETRE_NOUVELLE_AGENCE,
    PERIMETRE_TOUT_CONSERVER,
)
from core.models import Invitation, Membre, Organisation, Role, TypeCompte
from tests.support_comptes import agence_de, ajouter_membre, creer_compte, inviter_dans

PROFIL = {"raison_sociale": "Agence Dupont", "siret": "12345678901234", "activite": "Gestion locative", "telephone": "0102030405"}


def passer_pro(user, perimetre=PERIMETRE_TOUT_CONSERVER):
    t = PersonnelVersProfessionnel(auteur=user, organisation=agence_de(user), profil=PROFIL, perimetre=perimetre)
    return t.appliquer(motif="création de mon agence")


class TypeDeCompteTests(TestCase):
    def test_existing_and_new_agencies_default_to_personal(self):
        self.assertEqual(agence_de(creer_compte("ana")).type_compte, TypeCompte.PERSONNEL)


class PersonnelVersProfessionnelTests(TestCase):
    def setUp(self):
        self.ana = creer_compte("ana")
        self.agence = agence_de(self.ana)

    def test_plan_is_read_only_and_describes_the_change(self):
        plan = PersonnelVersProfessionnel(auteur=self.ana, organisation=self.agence, profil=PROFIL, perimetre=PERIMETRE_TOUT_CONSERVER).planifier()
        self.assertTrue(plan.possible)
        self.assertEqual(plan.type_actuel, TypeCompte.PERSONNEL)
        self.assertEqual(plan.type_futur, TypeCompte.PROFESSIONNEL)
        self.assertTrue(plan.consequences_donnees)
        self.assertEqual(EvenementCompte.objects.count(), 0)
        self.agence.refresh_from_db()
        self.assertEqual(self.agence.type_compte, TypeCompte.PERSONNEL)
        self.assertFalse(ProfilProfessionnel.objects.exists())

    def test_apply_keeps_the_agency_and_stores_the_professional_profile(self):
        resultat = passer_pro(self.ana)
        self.agence.refresh_from_db()
        self.assertEqual(self.agence.type_compte, TypeCompte.PROFESSIONNEL)
        self.assertEqual(self.agence.profil_professionnel.raison_sociale, "Agence Dupont")
        self.assertFalse(resultat.deja_applique)
        self.assertEqual(Membre.objects.get(user=self.ana, organisation=self.agence).role, Role.GERANT)

    def test_the_data_perimeter_must_be_chosen_explicitly(self):
        with self.assertRaises(TransformationRefuseeError):
            PersonnelVersProfessionnel(auteur=self.ana, organisation=self.agence, profil=PROFIL, perimetre="").appliquer(motif="x")
        self.agence.refresh_from_db()
        self.assertEqual(self.agence.type_compte, TypeCompte.PERSONNEL)

    def test_new_agency_perimeter_creates_an_empty_professional_agency_and_shares_nothing(self):
        resultat = passer_pro(self.ana, PERIMETRE_NOUVELLE_AGENCE)
        self.agence.refresh_from_db()
        self.assertEqual(self.agence.type_compte, TypeCompte.PERSONNEL)
        nouvelle = resultat.organisation
        self.assertNotEqual(nouvelle.pk, self.agence.pk)
        self.assertEqual(nouvelle.type_compte, TypeCompte.PROFESSIONNEL)
        self.assertEqual(list(nouvelle.membres.values_list("user_id", "role")), [(self.ana.pk, Role.GERANT)])

    def test_professional_information_is_required(self):
        with self.assertRaises(TransformationRefuseeError):
            PersonnelVersProfessionnel(auteur=self.ana, organisation=self.agence, profil={"raison_sociale": " "}, perimetre=PERIMETRE_TOUT_CONSERVER).appliquer(motif="x")

    def test_malformed_siret_is_refused(self):
        with self.assertRaises(TransformationRefuseeError):
            PersonnelVersProfessionnel(auteur=self.ana, organisation=self.agence, profil={**PROFIL, "siret": "12"}, perimetre=PERIMETRE_TOUT_CONSERVER).appliquer(motif="x")

    def test_a_non_manager_cannot_transform_the_agency(self):
        collab = ajouter_membre(self.agence, "bob")
        with self.assertRaises(TransformationNonAutoriseeError):
            PersonnelVersProfessionnel(auteur=collab, organisation=self.agence, profil=PROFIL, perimetre=PERIMETRE_TOUT_CONSERVER).appliquer(motif="x")
        self.assertFalse(PersonnelVersProfessionnel(auteur=collab, organisation=self.agence, profil=PROFIL, perimetre=PERIMETRE_TOUT_CONSERVER).planifier().possible)

    def test_a_stranger_cannot_transform_another_agency(self):
        autre = creer_compte("eve")
        with self.assertRaises(TransformationNonAutoriseeError):
            PersonnelVersProfessionnel(auteur=autre, organisation=self.agence, profil=PROFIL, perimetre=PERIMETRE_TOUT_CONSERVER).appliquer(motif="x")

    def test_replaying_is_idempotent(self):
        passer_pro(self.ana)
        rejeu = passer_pro(self.ana)
        self.assertTrue(rejeu.deja_applique)
        self.assertEqual(EvenementCompte.objects.count(), 1)

    def test_replaying_the_new_agency_variant_creates_no_second_agency(self):
        passer_pro(self.ana, PERIMETRE_NOUVELLE_AGENCE)
        avant = Organisation.objects.count()
        self.assertTrue(passer_pro(self.ana, PERIMETRE_NOUVELLE_AGENCE).deja_applique)
        self.assertEqual(Organisation.objects.count(), avant)

    def test_an_already_enterprise_agency_cannot_go_back_to_professional(self):
        Organisation.objects.filter(pk=self.agence.pk).update(type_compte=TypeCompte.ENTREPRISE)
        with self.assertRaises(TransformationRefuseeError):
            passer_pro(self.ana)

    def test_the_event_records_before_after_author_and_reason(self):
        passer_pro(self.ana)
        ev = EvenementCompte.objects.get()
        self.assertEqual((ev.scenario, ev.auteur, ev.organisation, ev.motif), ("personnel_vers_professionnel", self.ana, self.agence, "création de mon agence"))
        self.assertEqual(ev.avant["type_compte"], "personnel")
        self.assertEqual(ev.apres["type_compte"], "professionnel")


class ProfessionnelVersEquipeTests(TestCase):
    def setUp(self):
        self.ana = creer_compte("ana")
        passer_pro(self.ana)
        self.agence = agence_de(self.ana)

    def test_professional_becomes_team(self):
        ProfessionnelVersEquipe(auteur=self.ana, organisation=self.agence).appliquer(motif="on recrute")
        self.agence.refresh_from_db()
        self.assertEqual(self.agence.type_compte, TypeCompte.EQUIPE)

    def test_a_personal_account_cannot_jump_to_team(self):
        perso = creer_compte("zed")
        with self.assertRaises(TransformationRefuseeError):
            ProfessionnelVersEquipe(auteur=perso, organisation=agence_de(perso)).appliquer(motif="x")

    def test_non_manager_refused(self):
        collab = ajouter_membre(self.agence, "bob")
        with self.assertRaises(TransformationNonAutoriseeError):
            ProfessionnelVersEquipe(auteur=collab, organisation=self.agence).appliquer(motif="x")

    def test_idempotent(self):
        ProfessionnelVersEquipe(auteur=self.ana, organisation=self.agence).appliquer(motif="x")
        self.assertTrue(ProfessionnelVersEquipe(auteur=self.ana, organisation=self.agence).appliquer(motif="x").deja_applique)
        self.assertEqual(EvenementCompte.objects.filter(scenario="professionnel_vers_equipe").count(), 1)

    def test_a_plan_without_the_team_feature_blocks_the_plan_not_the_data(self):
        import datetime

        from abonnements.models import Abonnement, Plan
        plan = Plan.objects.create(code="solo", nom="Solo", prix_mensuel=0)
        Abonnement.objects.create(organisation=self.agence, plan=plan, debut=datetime.date.today())
        resume = ProfessionnelVersEquipe(auteur=self.ana, organisation=self.agence).planifier()
        self.assertFalse(resume.possible)
        self.assertTrue(any("offre" in b.lower() for b in resume.bloqueurs))
        with self.assertRaises(TransformationRefuseeError):
            ProfessionnelVersEquipe(auteur=self.ana, organisation=self.agence).appliquer(motif="x")


class EquipeVersEntrepriseTests(TestCase):
    def setUp(self):
        self.ana = creer_compte("ana")
        passer_pro(self.ana)
        self.agence = agence_de(self.ana)
        ProfessionnelVersEquipe(auteur=self.ana, organisation=self.agence).appliquer(motif="x")

    def test_team_becomes_enterprise(self):
        EquipeVersEntreprise(auteur=self.ana, organisation=self.agence).appliquer(motif="croissance")
        self.agence.refresh_from_db()
        self.assertEqual(self.agence.type_compte, TypeCompte.ENTREPRISE)

    def test_enterprise_requires_a_siret(self):
        ProfilProfessionnel.objects.filter(organisation=self.agence).update(siret="")
        plan = EquipeVersEntreprise(auteur=self.ana, organisation=self.agence).planifier()
        self.assertFalse(plan.possible)
        with self.assertRaises(TransformationRefuseeError):
            EquipeVersEntreprise(auteur=self.ana, organisation=self.agence).appliquer(motif="x")

    def test_enterprise_accepts_the_siret_at_the_same_time(self):
        ProfilProfessionnel.objects.filter(organisation=self.agence).update(siret="")
        EquipeVersEntreprise(auteur=self.ana, organisation=self.agence, siret="98765432109876").appliquer(motif="x")
        self.assertEqual(ProfilProfessionnel.objects.get(organisation=self.agence).siret, "98765432109876")

    def test_a_professional_agency_cannot_skip_the_team_step(self):
        autre = creer_compte("pro")
        passer_pro(autre)
        with self.assertRaises(TransformationRefuseeError):
            EquipeVersEntreprise(auteur=autre, organisation=agence_de(autre)).appliquer(motif="x")

    def test_idempotent(self):
        EquipeVersEntreprise(auteur=self.ana, organisation=self.agence).appliquer(motif="x")
        self.assertTrue(EquipeVersEntreprise(auteur=self.ana, organisation=self.agence).appliquer(motif="x").deja_applique)


class RattachementTests(TestCase):
    def setUp(self):
        self.gerant = creer_compte("gerant")
        passer_pro(self.gerant)
        self.agence = agence_de(self.gerant)
        self.zoe = creer_compte("zoe")
        self.perso_zoe = agence_de(self.zoe)
        self.invitation, self.jeton = inviter_dans(self.agence, self.gerant, "zoe@x.fr", Role.COLLABORATEUR)

    def appliquer(self, user=None, jeton=None):
        return RattachementOrganisation(auteur=user or self.zoe, jeton=jeton or self.jeton).appliquer(motif="je rejoins l'agence")

    def test_plan_names_the_agency_and_the_role_and_writes_nothing(self):
        plan = RattachementOrganisation(auteur=self.zoe, jeton=self.jeton).planifier()
        self.assertTrue(plan.possible)
        self.assertIn(self.agence.nom, " ".join(plan.situation_future))
        self.assertFalse(Membre.objects.filter(user=self.zoe, organisation=self.agence).exists())
        self.assertIsNone(Invitation.objects.get(pk=self.invitation.pk).utilisee_le)

    def test_joining_never_grants_admin_rights(self):
        self.appliquer()
        adhesion = Membre.objects.get(user=self.zoe, organisation=self.agence)
        self.assertEqual(adhesion.role, Role.COLLABORATEUR)
        from core.autorisation import peut
        from core.catalogue import EQUIPE_GERER
        zoe = type(self.zoe).objects.get(pk=self.zoe.pk)
        zoe.agence_active_id = self.agence.pk
        self.assertFalse(peut(zoe, EQUIPE_GERER, self.agence))

    def test_own_personal_agency_and_its_data_are_kept(self):
        self.appliquer()
        self.assertTrue(Membre.objects.filter(user=self.zoe, organisation=self.perso_zoe, role=Role.GERANT).exists())

    def test_another_address_cannot_use_the_invitation(self):
        autre = creer_compte("eve")
        with self.assertRaises(TransformationRefuseeError):
            self.appliquer(user=autre)
        self.assertIsNone(Invitation.objects.get(pk=self.invitation.pk).utilisee_le)

    def test_unknown_expired_or_revoked_invitation_is_refused(self):
        with self.assertRaises(TransformationRefuseeError):
            self.appliquer(jeton="inconnu")
        Invitation.objects.filter(pk=self.invitation.pk).update(revoquee_le=self.invitation.cree_le)
        with self.assertRaises(TransformationRefuseeError):
            self.appliquer()

    def test_idempotent(self):
        self.appliquer()
        self.assertTrue(self.appliquer().deja_applique)
        self.assertEqual(Membre.objects.filter(user=self.zoe, organisation=self.agence).count(), 1)
        self.assertEqual(EvenementCompte.objects.filter(scenario="rattachement_organisation").count(), 1)

    def test_an_inviter_who_lost_manager_rights_voids_the_invitation(self):
        Membre.objects.filter(user=self.gerant, organisation=self.agence).update(role=Role.LECTURE_SEULE)
        self.assertFalse(RattachementOrganisation(auteur=self.zoe, jeton=self.jeton).planifier().possible)

    def test_the_event_lives_in_the_joined_agency(self):
        self.appliquer()
        ev = EvenementCompte.objects.get(scenario="rattachement_organisation")
        self.assertEqual((ev.organisation, ev.auteur, ev.cible), (self.agence, self.zoe, self.zoe))
        self.assertEqual(ev.apres["role"], Role.COLLABORATEUR)


class PromotionTests(TestCase):
    def setUp(self):
        self.gerant = creer_compte("gerant")
        self.agence = agence_de(self.gerant)
        self.membre = ajouter_membre(self.agence, "bob")

    def promouvoir(self, auteur=None, cible=None, motif="il gère l'agence avec moi"):
        return PromotionAdministrateur(auteur=auteur or self.gerant, organisation=self.agence, cible=cible or self.membre).appliquer(motif=motif)

    def test_manager_promotes_a_member_and_it_is_logged(self):
        self.promouvoir()
        self.assertEqual(Membre.objects.get(user=self.membre, organisation=self.agence).role, Role.GERANT)
        ev = EvenementCompte.objects.get(scenario="membre_vers_administrateur")
        self.assertEqual((ev.avant["role"], ev.apres["role"], ev.motif, ev.cible), (Role.COLLABORATEUR, Role.GERANT, "il gère l'agence avec moi", self.membre))

    def test_a_collaborator_cannot_promote_anyone_not_even_self(self):
        with self.assertRaises(TransformationNonAutoriseeError):
            self.promouvoir(auteur=self.membre)

    def test_a_reason_is_mandatory(self):
        with self.assertRaises(TransformationRefuseeError):
            self.promouvoir(motif="  ")
        self.assertEqual(Membre.objects.get(user=self.membre).role, Role.COLLABORATEUR)

    def test_target_must_belong_to_the_agency(self):
        etranger = creer_compte("eve")
        with self.assertRaises(TransformationRefuseeError):
            self.promouvoir(cible=etranger)

    def test_inactive_target_is_refused(self):
        type(self.membre).objects.filter(pk=self.membre.pk).update(is_active=False)
        with self.assertRaises(TransformationRefuseeError):
            self.promouvoir()

    def test_idempotent(self):
        self.promouvoir()
        self.assertTrue(self.promouvoir().deja_applique)
        self.assertEqual(EvenementCompte.objects.filter(scenario="membre_vers_administrateur").count(), 1)

    def test_agency_role_is_cleared_so_the_manager_rights_apply(self):
        from core.models import RoleDefini
        role = RoleDefini.objects.create(organisation=self.agence, code="x", nom="X")
        Membre.objects.filter(user=self.membre).update(role=Role.LECTURE_SEULE, role_agence=role)
        self.promouvoir()
        self.assertIsNone(Membre.objects.get(user=self.membre).role_agence)

    def test_a_manager_of_another_agency_cannot_promote_here(self):
        autre = creer_compte("eve")
        with self.assertRaises(TransformationNonAutoriseeError):
            self.promouvoir(auteur=autre)
