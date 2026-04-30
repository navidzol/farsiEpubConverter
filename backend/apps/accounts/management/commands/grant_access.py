from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

User = get_user_model()


class Command(BaseCommand):
    help = "Grant unlimited access to a user by email"

    def add_arguments(self, parser):
        parser.add_argument("email", type=str, help="User email to grant access to")
        parser.add_argument(
            "--revoke",
            action="store_true",
            help="Revoke unlimited access instead of granting",
        )

    def handle(self, *args, **options):
        email = options["email"]
        revoke = options["revoke"]

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            self.stderr.write(self.style.ERROR(f"User '{email}' not found."))
            return

        user.unlimited_access = not revoke
        user.save(update_fields=["unlimited_access"])

        action = "Revoked" if revoke else "Granted"
        self.stdout.write(self.style.SUCCESS(f"{action} unlimited access for {email}"))
