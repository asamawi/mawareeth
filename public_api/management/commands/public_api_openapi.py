"""Write public_api/openapi.json, or with --check fail when it is out of date."""
import json

from django.core.management.base import BaseCommand, CommandError

from public_api import openapi, views


class Command(BaseCommand):
    help = 'Write the public OpenAPI document from the live codes and presets.'
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true', help='write nothing; fail when the file is out of date')

    def handle(self, *args, **options):
        path = views.DOCUMENT
        if not options['check']:
            path.write_bytes(openapi.render(openapi.build()).encode('utf-8'))
            self.stdout.write(f'wrote {path}')
            return
        try:
            text = path.read_bytes().decode('utf-8')
            document = json.loads(text)
        except (OSError, ValueError):
            raise CommandError(f'{path} is missing or is not UTF-8 JSON') from None
        found = openapi.differences(document)
        if not found and text != openapi.render(document):
            found = ['the file is not written as the command writes it']
        if found:
            raise CommandError('\n'.join([f'{path} is out of date; run manage.py public_api_openapi', *found]))
        self.stdout.write(f'{path} is current')
