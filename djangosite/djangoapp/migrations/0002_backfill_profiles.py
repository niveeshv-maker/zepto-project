from django.db import migrations


def create_missing_profiles(apps, schema_editor):
    """Users created before the Profile model existed get a role:
    superusers -> admin, everyone else -> customer."""
    User = apps.get_model('auth', 'User')
    Profile = apps.get_model('djangoapp', 'Profile')
    for user in User.objects.filter(profile__isnull=True):
        Profile.objects.create(user=user, role='admin' if user.is_superuser else 'customer')


class Migration(migrations.Migration):

    dependencies = [
        ('djangoapp', '0001_initial'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.RunPython(create_missing_profiles, migrations.RunPython.noop),
    ]
