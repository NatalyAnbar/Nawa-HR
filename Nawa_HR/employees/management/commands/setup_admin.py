from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts import emails
from employees.models import Employee, RoleAssignment
from organization.models import Department, Role

User = get_user_model()

DEPARTMENT_NAME = "Management"
ROLE_NAME = "Company Admin"


class Command(BaseCommand):
    help = (
        "Create the first admin: the Management department, the Company Admin "
        "role and an employee holding it, who gets an invite email to set a password. "
        "Run it once on a new database; the admin sets up everything else."
    )

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="The admin's email address.")
        parser.add_argument("--first-name", required=True)
        parser.add_argument("--last-name", required=True)

    def handle(self, *args, **options):
        email = options["email"].lower()

        department, _ = Department.objects.get_or_create(name=DEPARTMENT_NAME)
        role, _ = Role.objects.get_or_create(
            name=ROLE_NAME,
            department=department,
            defaults={"access": Role.Access.ADMIN},
        )
        # Someone may have created a role with this name but another access level
        if role.access != Role.Access.ADMIN:
            raise CommandError(
                f'The role "{ROLE_NAME}" exists but doesn\'t give admin access.'
            )

        today = timezone.localdate()
        with transaction.atomic():
            # No password given, so the account gets an unusable one
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "first_name": options["first_name"],
                    "last_name": options["last_name"],
                    "is_staff": True,
                    "is_superuser": True,
                },
            )

            if not created:
                user.is_staff = True
                user.is_superuser = True
                user.save(update_fields=["is_staff", "is_superuser"])

            employee = Employee.objects.create(user=user, hire_date=today)
            RoleAssignment.objects.create(
                employee=employee, role=role, started_at=today
            )
            transaction.on_commit(lambda: emails.send_invite_mail(user), robust=True)

        self.stdout.write(
            self.style.SUCCESS(
                f"Created the admin {email}. An invite email is on its way to set a password."
            )
        )
