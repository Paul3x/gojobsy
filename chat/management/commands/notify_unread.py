from django.core.management.base import BaseCommand

from chat.notifications import send_due_notifications


class Command(BaseCommand):
    help = 'Email people whose unread-message notification is due (run every 15 minutes).'

    def handle(self, *args, **options):
        sent, failed = send_due_notifications()
        self.stdout.write(f'{sent} sent, {failed} failed')
