"""Data migration: starter articles for the mini-CMS + a "Drive organisers" group.

lec10a (Groups & Permissions): the group gets Django's default model permissions
(add/change/view drive, add/change/view article). Any user put in this group can
use /drives/new/ (permission_required) without being a superuser.
"""
from django.db import migrations
from django.utils import timezone

ARTICLES = [
    ("Before you donate: five simple tips", "tips",
     "Eat, drink, sleep — small things that make donating easier.",
     "Drink plenty of water the day before and the morning of your donation.\n\n"
     "Eat a proper meal a few hours before, ideally with iron-rich foods.\n\n"
     "Get a good night's sleep and bring photo ID.\n\n"
     "Wear a shirt with sleeves that roll up easily.\n\n"
     "Tell the staff about any medication you take — they will check if it matters."),
    ("After you donate: looking after yourself", "tips",
     "Rest for a few minutes, have a snack and avoid heavy exercise for the day.",
     "Stay seated for a few minutes and have the snack and drink offered to you.\n\n"
     "Keep the bandage on for a few hours and avoid heavy lifting with that arm.\n\n"
     "Drink extra fluids for the next day.\n\n"
     "If you feel light-headed, sit or lie down until it passes.\n\n"
     "Whole blood can be given again after 56 days — LifeDrop's dashboard tells you when."),
    ("Which blood types can help which patients?", "tips",
     "O- can help everyone; AB+ can receive from everyone. Here is the full picture.",
     "Red-cell compatibility decides who can give to whom.\n\n"
     "O- donors can give to every patient, which is why O- is always in demand.\n\n"
     "AB+ patients can receive from every type.\n\n"
     "Every LifeDrop request lists the donor types that are compatible, and the "
     "Compatibility page shows the whole table."),
    ("Holiday Critical-Stock Drive announced", "news",
     "Supplies drop over the holidays. Reserve a seat at the December 20 drive.",
     "Blood supplies usually fall over the holiday season, when regular donors travel.\n\n"
     "The Holiday Critical-Stock Drive at Windsor Regional Hospital runs from 08:00 to "
     "18:00 on December 20. Seats are limited — reserve one on the Drives page; no "
     "account is needed."),
]

GROUP = "Drive organisers"
PERMS = ["add_donationdrive", "change_donationdrive", "view_donationdrive",
         "add_article", "change_article", "view_article"]


def forwards(apps, schema_editor):
    Article = apps.get_model("donors", "Article")
    for title, cat, summary, body in ARTICLES:
        slug = title.lower()
        for ch in ":,?—'":
            slug = slug.replace(ch, "")
        slug = "-".join(slug.split())[:150]
        Article.objects.get_or_create(slug=slug, defaults=dict(
            title=title, category=cat, summary=summary, body=body,
            is_published=True, created_at=timezone.now()))

    # make sure the default permissions exist before linking them to the group
    from django.contrib.auth.management import create_permissions
    app_config = apps.get_app_config("donors")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    app_config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    group, _ = Group.objects.get_or_create(name=GROUP)
    group.permissions.set(Permission.objects.filter(
        content_type__app_label="donors", codename__in=PERMS))


def backwards(apps, schema_editor):
    apps.get_model("auth", "Group").objects.filter(name=GROUP).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("donors", "0007_articles_cms_and_meta"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]
    operations = [migrations.RunPython(forwards, backwards)]
