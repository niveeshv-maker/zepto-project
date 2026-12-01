from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from djangoapp.models import Profile


class Command(BaseCommand):
    help = 'Makes an existing user an Admin (site role + access to /admin/).  Usage: make_admin <username>'

    def add_arguments(self, parser):
        parser.add_argument('username')

    def handle(self, *args, **options):
        try:
            user = User.objects.get(username=options['username'])
        except User.DoesNotExist:
            names = ', '.join(User.objects.values_list('username', flat=True)) or '(no users yet)'
            raise CommandError(f"No user '{options['username']}'. Existing users: {names}")
        profile, _ = Profile.objects.get_or_create(user=user)
        profile.role = Profile.ADMIN
        profile.save()                      # save() also sets is_staff + is_superuser
        self.stdout.write(self.style.SUCCESS(f'{user.username} is now an Admin and can open /admin/.'))
