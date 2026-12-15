from django.core.mail import send_mail
from django.conf import settings


def send_leave_approval_email(employee_email, leave_type, start_date, end_date, total_days):
    """
    Send an email to the employee informing them that their leave request has been approved.
    """
    subject = "Leave Request Approved"
    message = (
        f"Dear {employee_email},\n\n"
        f"We are pleased to inform you that your leave request has been approved.\n\n"
        f"Details:\n"
        f"- Leave Type: {leave_type}\n"
        f"- Start Date: {start_date}\n"
        f"- End Date: {end_date}\n"
        f"- Total Days: {total_days}\n\n"
        f"Please ensure that all your pending tasks are handed over before your leave begins. "
        f"If you have any questions, feel free to reach out.\n\n"
        f"Enjoy your time off!\n\n"
        f"Best regards,\n"
        f"HR Team"
    )
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [employee_email],
        fail_silently=False,
    )


def send_leave_rejection_email(employee_email, leave_type, start_date, end_date, total_days, reason=""):
    """
    Send an email to the employee informing them that their leave request has been rejected.
    """
    subject = "Leave Request Rejected"
    message = (
        f"Dear {employee_email},\n\n"
        f"We regret to inform you that your leave request has been rejected.\n\n"
        f"Details:\n"
        f"- Leave Type: {leave_type}\n"
        f"- Start Date: {start_date}\n"
        f"- End Date: {end_date}\n"
        f"- Total Days: {total_days}\n\n"
        f"Reason for rejection: {reason or 'Not specified'}\n\n"
        f"If you have any questions or would like to discuss this further, "
        f"please contact your manager or the HR team.\n\n"
        f"Best regards,\n"
        f"HR Team"
    )
    send_mail(
        subject,
        message,
        settings.DEFAULT_FROM_EMAIL,
        [employee_email],
        fail_silently=False,
    )