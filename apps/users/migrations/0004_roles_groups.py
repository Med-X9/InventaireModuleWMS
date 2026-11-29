"""Crée les groupes de rôles : admin, superviseur, direction, operateur."""
from django.db import migrations

ROLES = ('admin', 'superviseur', 'direction', 'operateur')


def create_groups(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    existing = {name.lower() for name in Group.objects.values_list('name', flat=True)}
    for role in ROLES:
        if role not in existing:
            Group.objects.create(name=role)


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0003_historicaluserapp_comptage_userapp_comptage'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(create_groups, migrations.RunPython.noop),
    ]
