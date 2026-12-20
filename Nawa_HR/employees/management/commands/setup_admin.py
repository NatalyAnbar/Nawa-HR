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
        "Create or update the first admin: the Management department, the Company Admin "
        "role and an employee holding it. "
        "If the user already exists, it updates their permissions and ensures an Employee exists."
    )

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="The admin's email address.")
        parser.add_argument("--first-name", required=True)
        parser.add_argument("--last-name", required=True)

    def handle(self, *args, **options):
        email = options["email"].lower()

        # 1. Department + Role (get_or_create to be idempotent)
        department, _ = Department.objects.get_or_create(name=DEPARTMENT_NAME)
        role, _ = Role.objects.get_or_create(
            name=ROLE_NAME,
            department=department,
            defaults={"access": Role.Access.ADMIN},
        )
        if role.access != Role.Access.ADMIN:
            raise CommandError(
                f'The role "{ROLE_NAME}" exists but doesn\'t give admin access.'
            )

        today = timezone.localdate()

        # 2. User (get_or_create to avoid IntegrityError if email exists)
        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "first_name": options["first_name"],
                "last_name": options["last_name"],
            },
        )

        # 3. Update permissions if user already exists
        if not created:
            user.is_staff = True
            user.is_superuser = True
            user.first_name = options["first_name"]
            user.last_name = options["last_name"]
            user.save(
                update_fields=["is_staff", "is_superuser", "first_name", "last_name"]
            )

        # 4. Ensure the user has an Employee + RoleAssignment
        with transaction.atomic():
            employee = Employee.objects.filter(user=user).first()
            if not employee:
                employee = Employee.objects.create(user=user, hire_date=today)
                RoleAssignment.objects.create(
                    employee=employee, role=role, started_at=today
                )
                transaction.on_commit(
                    lambda: emails.send_invite_mail(user), robust=True
                )
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created the admin {email} with Employee + RoleAssignment."
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"User {email} already has an Employee. Permissions updated."
                    )
                )
