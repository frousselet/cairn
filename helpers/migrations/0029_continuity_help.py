"""The pages of module 10 (business continuity) get their help.

The eight pages are new : the registers of the impact analyses, the
continuity plans, the exercises and the activations, and the page of each
record. Each help is titled with the name of the page and says, in plain
words, what the thing is, with an example, and what to do first
(docs/sdk/usability-standard.md, rule W4).

Only a missing row is created : a help someone already wrote under one of
these keys is left as it is. Reversing leaves the rows where they are.
"""

from django.db import migrations

# key -> ((English title, English text), (French title, French text))
HELP = {
    "continuity.analysis_list": (
        ("Business impact analyses",
         "A business impact analysis says how much a disruption hurts and how fast things must come back. For example : billing may stop for a day, not for three. Create an analysis for a scope, then add one entry per critical activity or essential asset, with its maximum tolerable downtime, recovery time objective and recovery point objective, in hours."),
        ("Analyses d'impact sur l'activité",
         "Une analyse d'impact sur l'activité indique le préjudice d'une interruption et le délai de reprise nécessaire. Par exemple : la facturation peut s'arrêter une journée, pas trois. Créez une analyse pour un périmètre, puis ajoutez une entrée par activité critique ou bien essentiel, avec sa durée maximale d'interruption tolérable, son délai de reprise visé et sa perte de données maximale admissible, en heures."),
    ),
    "continuity.analysis_detail": (
        ("Business impact analysis",
         "This page holds the entries of one business impact analysis. Each entry scores the harm of a disruption at each duration, from 1 (negligible) to 4 (critical), and sets how fast it must come back. For example : payroll, critical after 72 hours. Add the entries, score their impacts, then submit the analysis : once validated, its figures are written on the essential assets."),
        ("Analyse d'impact sur l'activité",
         "Cette page réunit les entrées d'une analyse d'impact sur l'activité. Chaque entrée note le préjudice d'une interruption à chaque durée, de 1 (négligeable) à 4 (critique), et fixe le délai de reprise. Par exemple : la paie, critique après 72 heures. Ajoutez les entrées, notez leurs impacts, puis soumettez l'analyse : une fois validée, ses valeurs sont reportées sur les biens essentiels."),
    ),
    "continuity.plan_list": (
        ("Continuity plans",
         "A continuity plan says how the organisation keeps going or comes back after a disruption. For example : a disaster recovery plan that moves the main applications to the standby data centre within four hours. Create a plan, choose what it covers, write its strategy and activation criteria, add its recovery steps, then submit it for approval."),
        ("Plans de continuité",
         "Un plan de continuité indique comment l'organisation continue ou reprend après une interruption. Par exemple : un plan de reprise d'activité qui bascule les applications principales sur le centre de données de secours en quatre heures. Créez un plan, choisissez ce qu'il couvre, rédigez sa stratégie et ses critères d'activation, ajoutez ses étapes de reprise, puis soumettez-le à l'approbation."),
    ),
    "continuity.plan_detail": (
        ("Continuity plan",
         "This page holds one continuity plan, its recovery steps, its exercises and its activations. Each step is owned by a role and timed from the activation, for example : start the standby servers within two hours. The plan is flagged when recovery takes longer than a recovery time objective it covers. Complete it, submit it, then plan its first exercise once it is active."),
        ("Plan de continuité",
         "Cette page réunit un plan de continuité, ses étapes de reprise, ses exercices et ses activations. Chaque étape est confiée à un rôle et datée depuis l'activation, par exemple : démarrer les serveurs de secours en deux heures. Le plan est signalé quand sa reprise dépasse un délai de reprise visé qu'il couvre. Complétez-le, soumettez-le, puis planifiez son premier exercice une fois actif."),
    ),
    "continuity.exercise_list": (
        ("Continuity exercises",
         "An exercise tests a continuity plan before a real disruption does. For example : a tabletop where the crisis team talks through a fire in the server room, or a technical recovery of the billing system from its backups. Plan an exercise of an active plan, record how long recovery took and what to change, then have it validated."),
        ("Exercices de continuité",
         "Un exercice teste un plan de continuité avant qu'une vraie interruption ne le fasse. Par exemple : un exercice sur table où la cellule de crise déroule un incendie dans la salle serveurs, ou une reprise technique de la facturation depuis ses sauvegardes. Planifiez un exercice d'un plan actif, enregistrez le temps de reprise et ce qu'il faut changer, puis faites-le valider."),
    ),
    "continuity.exercise_detail": (
        ("Continuity exercise",
         "This page holds one exercise of a continuity plan and its results. For example : the failover took 5 hours where the plan aims at 4. Fill in the date, the outcome and the recovery time reached, then record the results : they are frozen. A partial or failed exercise, once validated, raises a finding."),
        ("Exercice de continuité",
         "Cette page réunit un exercice d'un plan de continuité et ses résultats. Par exemple : la bascule a pris 5 heures là où le plan en vise 4. Indiquez la date, le résultat et le délai de reprise atteint, puis enregistrez les résultats : ils sont alors figés. Un exercice partiel ou en échec, une fois validé, permet de relever un constat."),
    ),
    "continuity.activation_list": (
        ("Plan activations",
         "An activation records a real use of a continuity plan. For example : the disaster recovery plan activated at 6 a.m. after the main data centre flooded. Activate a plan from its page or from an incident : the people who own its steps are told, and a log records every step reached until the plan is stood down."),
        ("Activations de plan",
         "Une activation enregistre un usage réel d'un plan de continuité. Par exemple : le plan de reprise d'activité activé à 6 h après l'inondation du centre de données principal. Activez un plan depuis sa page ou depuis un incident : les personnes chargées de ses étapes sont prévenues, et un journal enregistre chaque étape atteinte jusqu'à la fin de l'activation."),
    ),
    "continuity.activation_detail": (
        ("Plan activation",
         "This page follows one activation of a continuity plan as it happens. Its log records, with their time, what happens and each recovery step reached, and is never edited. For example : standby servers started at 7:40. Mark each step reached, then stand the activation down when activities are back : the recovery time reached is computed."),
        ("Activation de plan",
         "Cette page suit en direct une activation de plan de continuité. Son journal enregistre, avec leur heure, ce qui se passe et chaque étape de reprise atteinte, sans jamais être modifié. Par exemple : serveurs de secours démarrés à 7 h 40. Marquez chaque étape atteinte, puis mettez fin à l'activation quand les activités ont repris : le délai de reprise atteint est calculé."),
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
        ("helpers", "0028_training_help"),
    ]

    operations = [
        migrations.RunPython(write_the_help, migrations.RunPython.noop),
    ]
