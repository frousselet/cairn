# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
"""The pages of the training module get their help.

Each help is titled with the name of the page and says, in plain words, what
the thing is, with an example, and what to do first (docs/sdk/usability-standard.md,
rule W4). Only a missing row is created : a help someone already wrote under
one of these keys is left as it is. Reversing leaves the rows where they are.
"""

from django.db import migrations

# key -> ((English title, English text), (French title, French text))
HELP = {
    "training.course_list": (
        ("Training courses",
         "A training course is something people follow to learn about security. For example : the annual "
         "awareness module, a phishing simulation, or a secure development training. Create a course, say how "
         "long a completion counts, then activate it : campaigns can then deliver it."),
        ("Formations",
         "Une formation est ce que les personnes suivent pour apprendre la sécurité. Par exemple : le module "
         "annuel de sensibilisation, une simulation d'hameçonnage, ou une formation au développement sécurisé. "
         "Créez une formation, indiquez combien de temps une réalisation compte, puis activez-la : des campagnes "
         "peuvent alors la diffuser."),
    ),
    "training.course_detail": (
        ("Training course",
         "A training course says what is taught, how, and how long a completion stays valid. Fill in its cards, link the requirements it answers, then activate it. Once active, launch a "
         "campaign to ask people to follow it."),
        ("Formation",
         "Une formation dit ce qui est enseigné, comment, et combien de temps une réalisation reste valable. "
         "Complétez ses cartes, reliez les exigences auxquelles elle répond, puis activez-la. "
         "Une fois active, lancez une campagne pour demander aux personnes de la suivre."),
    ),
    "training.competency_list": (
        ("Competencies",
         "A competency is what the organisation requires a role to know. For example : annual security awareness "
         "for everyone, or incident handling for the on-call team. Create one, choose the roles or groups that "
         "need it and the courses that give it, then activate it."),
        ("Compétences",
         "Une compétence est ce que l'organisation exige qu'un rôle sache. Par exemple : la sensibilisation "
         "annuelle pour tous, ou la gestion des incidents pour l'équipe d'astreinte. Créez-en une, choisissez les "
         "rôles ou les groupes qui en ont besoin et les formations qui la donnent, puis activez-la."),
    ),
    "training.competency_detail": (
        ("Competency",
         "A competency is held while one of its courses was completed and is still valid. The table shows, for each person, whether it is up to date, expiring, expired or missing. "
         "Choose at least one course before activating it."),
        ("Compétence",
         "Une compétence est détenue tant qu'une de ses formations a été réalisée et reste valable. Le tableau montre, pour chaque personne, si elle est à jour, expire bientôt, a expiré "
         "ou manque. Choisissez au moins une formation avant de l'activer."),
    ),
    "training.campaign_list": (
        ("Training campaigns",
         "A training campaign asks a group of people to follow one course by a date. For example : the 2026 "
         "awareness for all staff, or a webinar for the managers. Create a campaign, choose its audience, then "
         "launch it : each person gets an enrolment and a reminder."),
        ("Campagnes de formation",
         "Une campagne de formation demande à un groupe de personnes de suivre une formation avant une date. "
         "Par exemple : la sensibilisation 2026 pour tout le personnel, ou un webinaire pour les managers. Créez "
         "une campagne, choisissez son public, puis lancez-la : chaque personne reçoit une inscription et une "
         "relance."),
    ),
    "training.campaign_detail": (
        ("Training campaign",
         "A training campaign keeps one enrolment per person : who followed the course, and when. "
         "Choose the audience, then launch it. Record the completions yourself, import them from a file of your "
         "training platform, or let people declare them when the course allows it."),
        ("Campagne de formation",
         "Une campagne de formation garde une inscription par personne : qui a suivi la formation, et quand. "
         "Choisissez le public, puis lancez-la. Saisissez les réalisations vous-même, importez-les depuis "
         "un fichier de votre plateforme de formation, ou laissez les personnes les déclarer quand la formation "
         "le permet."),
    ),
    "training.matrix": (
        ("Competency matrix",
         "The competency matrix shows the competencies each person must hold, and whether each is up to date. "
         "Filter it by scope, role or status to find who must be trained next, and export it for an "
         "audit."),
        ("Matrice des compétences",
         "La matrice des compétences montre les compétences que chaque personne doit détenir, et si chacune est "
         "à jour. Filtrez-la par périmètre, rôle ou statut pour trouver qui former en priorité, et "
         "exportez-la pour un audit."),
    ),
    "training.my_trainings": (
        ("My trainings",
         "My trainings lists the courses you must follow and your competencies. Follow each course before its due date. When the course allows it, declare it completed "
         "yourself; otherwise your trainer records it."),
        ("Mes formations",
         "Mes formations liste les formations que vous devez suivre et vos compétences. "
         "Suivez chaque formation avant son échéance. Quand la formation le permet, déclarez-la réalisée "
         "vous-même ; sinon, votre formateur l'enregistre."),
    ),
}


def write_the_help(apps, schema_editor):
    HelpContent = apps.get_model("helpers", "HelpContent")
    for key, texts in HELP.items():
        for language, (title, body) in zip(("en", "fr"), texts):
            if not HelpContent.objects.filter(key=key, language=language).exists():
                HelpContent.objects.create(key=key, language=language, title=title, body=body)


class Migration(migrations.Migration):

    dependencies = [
        ("helpers", "0027_agent_skill_help"),
    ]

    operations = [
        migrations.RunPython(write_the_help, migrations.RunPython.noop),
    ]
