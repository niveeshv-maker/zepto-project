from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from djangoapp.models import Profile


class Command(BaseCommand):
    help = 'Creates one demo user per role (starter products are loaded by `migrate`).'

    def handle(self, *args, **options):
        demo_users = [
            ('admin1', 'admin@zepto.test', Profile.ADMIN),
            ('manager1', 'manager@zepto.test', Profile.MANAGER),
            ('customer1', 'customer@zepto.test', Profile.CUSTOMER),
        ]
        for username, email, role in demo_users:
            user, created = User.objects.get_or_create(username=username, defaults={'email': email})
            if created:
                user.set_password('Zepto@12345')
                user.save()
            profile = user.profile
            profile.role = role
            profile.save()

        self.stdout.write(self.style.SUCCESS(
            'Demo users ready. Logins: admin1 / manager1 / customer1  (password: Zepto@12345)'))
