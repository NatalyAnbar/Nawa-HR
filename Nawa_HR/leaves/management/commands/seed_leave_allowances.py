from django.core.management.base import BaseCommand
from organization.models import Role, Department
from leaves.models import LeaveType, RoleLeaveAllowance


class Command(BaseCommand):
    help = "Seed default leave types, roles, and role leave allowances."

    def handle(self, *args, **options):
        # 1. Leave types
        annual, _ = LeaveType.objects.get_or_create(
            name="Annual",
            defaults={"max_days_per_year": 21, "is_paid": True},
        )
        sick, _ = LeaveType.objects.get_or_create(
            name="Sick",
            defaults={"max_days_per_year": 14, "is_paid": True},
        )
        unpaid, _ = LeaveType.objects.get_or_create(
            name="Unpaid",
            defaults={"max_days_per_year": 30, "is_paid": False},
        )

        # 2. Departments
        management, _ = Department.objects.get_or_create(name="Management")
        engineering, _ = Department.objects.get_or_create(name="Engineering")
        hr_dept, _ = Department.objects.get_or_create(name="HR")
        finance, _ = Department.objects.get_or_create(name="Finance")
        sales, _ = Department.objects.get_or_create(name="Sales")

        # 3. Roles (realistic for a software company)
        roles = [
            ("CEO", management),
            ("CTO", management),
            ("HR Manager", hr_dept),
            ("Engineering Manager", engineering),
            ("Senior Backend Developer", engineering),
            ("Backend Developer", engineering),
            ("Frontend Developer", engineering),
            ("DevOps Engineer", engineering),
            ("QA Engineer", engineering),
            ("Accountant", finance),
            ("Sales Representative", sales),
            ("Customer Support", sales),
        ]

        role_objects = {}
        for name, dept in roles:
            role, _ = Role.objects.get_or_create(name=name, department=dept)
            role_objects[name] = role

        # 4. Allowances per role and leave type
        allowances = [
            # (role_name, leave_type, days)
            ("CEO", annual, 30),
            ("CEO", sick, 14),
            ("CTO", annual, 30),
            ("CTO", sick, 14),
            ("HR Manager", annual, 25),
            ("HR Manager", sick, 14),
            ("Engineering Manager", annual, 25),
            ("Engineering Manager", sick, 14),
            ("Senior Backend Developer", annual, 21),
            ("Senior Backend Developer", sick, 14),
            ("Backend Developer", annual, 21),
            ("Backend Developer", sick, 14),
            ("Frontend Developer", annual, 21),
            ("Frontend Developer", sick, 14),
            ("DevOps Engineer", annual, 21),
            ("DevOps Engineer", sick, 14),
            ("QA Engineer", annual, 21),
            ("QA Engineer", sick, 14),
            ("Accountant", annual, 21),
            ("Accountant", sick, 14),
            ("Sales Representative", annual, 21),
            ("Sales Representative", sick, 14),
            ("Customer Support", annual, 21),
            ("Customer Support", sick, 14),
        ]

        for role_name, leave_type, days in allowances:
            role = role_objects[role_name]
            obj, created = RoleLeaveAllowance.objects.get_or_create(
                role=role,
                leave_type=leave_type,
                defaults={"days": days},
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created allowance: {role.name} - {leave_type.name}: {days} days"
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING(
                        f"Allowance already exists: {role.name} - {leave_type.name}"
                    )
                )

        self.stdout.write(self.style.SUCCESS("Seed completed successfully."))