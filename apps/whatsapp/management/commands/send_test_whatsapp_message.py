from django.core.management.base import BaseCommand, CommandError

from apps.whatsapp.services import missing_whatsapp_settings, send_whatsapp_text_message


class Command(BaseCommand):
    help = 'Send a test WhatsApp text message through the Cloud API. Run manually only.'

    def add_arguments(self, parser):
        parser.add_argument('--to', required=True, help='Recipient in E.164 format, for example +14155550123.')
        parser.add_argument('--message', required=True, help='Text body to send.')

    def handle(self, *args, **options):
        missing = missing_whatsapp_settings()
        if missing:
            raise CommandError(f"Missing configuration: {', '.join(missing)}. See docs/WHATSAPP_SETUP.md.")

        result = send_whatsapp_text_message(options['to'], options['message'])
        if not result['ok']:
            raise CommandError(f"Send failed: {result['error']}")

        self.stdout.write(self.style.SUCCESS(f"Accepted by WhatsApp. Message ID: {result['message_id']}"))
