from django.core.mail import send_mail
from django.conf import settings


def send_leave_email(
    employee_email,
    subject,
    leave_type,
    start_date,
    end_date,
    total_days,
    intro_text,
    closing_text="",
    extra_text="",
):
    """
    Shared function to send leave-related emails
    (approval, rejection, cancellation).
    """
    message = (
        f"Dear {employee_email},\n\n"
        f"{intro_text}\n\n"
        f"Details:\n"
        f"- Leave Type: {leave_type}\n"
        f"- Start Date: {start_date}\n"
        f"- End Date: {end_date}\n"
        f"- Total Days: {total_days}\n\n"
        f"{extra_text}"
        f"{closing_text}\n\n"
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


def send_leave_approval_email(
    employee_email, leave_type, start_date, end_date, total_days
):
    send_leave_email(
        employee_email=employee_email,
        subject="Leave Request Approved",
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        total_days=total_days,
        intro_text=(
            "We are pleased to inform you that your leave request has been approved."
        ),
        closing_text=(
            "Please ensure that all your pending tasks are handed over before your leave begins.\n"
            "Enjoy your time off!"
        ),
    )


def send_leave_rejection_email(
    employee_email, leave_type, start_date, end_date, total_days, reason=""
):
    send_leave_email(
        employee_email=employee_email,
        subject="Leave Request Rejected",
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        total_days=total_days,
        intro_text=(
            "We regret to inform you that your leave request has been rejected."
        ),
        extra_text=f"Reason for rejection: {reason or 'Not specified'}\n\n",
        closing_text=(
            "If you have any questions or would like to discuss this further, "
            "please contact your manager or the HR team."
        ),
    )


def send_leave_cancellation_email(
    employee_email, leave_type, start_date, end_date, total_days
):
    send_leave_email(
        employee_email=employee_email,
        subject="Leave Request Cancelled",
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        total_days=total_days,
        intro_text=(
            "This is to confirm that your leave request has been cancelled."
        ),
        closing_text=(
            "If you didn't request this cancellation, please contact HR immediately."
        ),
    )