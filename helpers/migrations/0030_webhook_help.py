"""The webhook pages get their help.

The two pages are new : the register of the webhooks and the page of one
webhook. Each help is titled with the name of the page and says, in plain
words, what the thing is, with an example, and what to do first
(docs/sdk/usability-standard.md, rule W4).

Only a missing row is created : a help someone already wrote under one of
these keys is left as it is. Reversing leaves the rows where they are.
"""

from django.db import migrations

# key -> ((English title, English text), (French title, French text))
HELP = {
    "webhooks.webhook_list": (
        ("Webhooks",
         "A webhook sends the events of Cairn to another tool as they happen. For example : a risk created, an incident closed, a document validated, posted to your ticketing tool. Create a webhook with the address of the receiver and the events it needs, then give the receiver its secret : it checks that each event comes from Cairn."),
        ("Webhooks",
         "Un webhook envoie les événements de Cairn à un autre outil au moment où ils se produisent. Par exemple : un risque créé, un incident clos, un document validé, transmis à votre outil de tickets. Créez un webhook avec l'adresse du destinataire et les événements dont il a besoin, puis donnez au destinataire son secret : il vérifie que chaque événement vient bien de Cairn."),
    ),
    "webhooks.webhook_detail": (
        ("Webhook",
         "This page holds one webhook, its secret and its last deliveries. Each delivery says what was sent and how the receiver answered, for example : failed, the receiver answered with an error. A webhook only sends what you may read yourself. Send a test event to check the receiver, and replace the secret if it may have leaked."),
        ("Webhook",
         "Cette page réunit un webhook, son secret et ses dernières livraisons. Chaque livraison indique ce qui a été envoyé et la réponse du destinataire, par exemple : en échec, le destinataire a répondu par une erreur. Un webhook n'envoie que ce que vous pouvez lire vous-même. Envoyez un événement de test pour vérifier le destinataire, et remplacez le secret s'il a pu fuiter."),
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
        ("helpers", "0029_continuity_help"),
    ]

    operations = [
        migrations.RunPython(write_the_help, migrations.RunPython.noop),
    ]
