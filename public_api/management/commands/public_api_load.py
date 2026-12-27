"""Exit 0: every gate passed. Exit 1: a gate missed. Exit 2: the run cannot be trusted, and no result is written."""
import json
import os
import tempfile

from django.core.management.base import BaseCommand

from api.capacity import SetupError
from public_api import load


class Command(BaseCommand):
    help = 'Drive running slots over HTTP and check the capacity gates of the public API and the MCP server.'

    def add_arguments(self, parser):
        parser.add_argument('--target', action='append', default=[], help='a slot, such as http://app-blue:8000; '
                                                                         'give it at least twice')
        parser.add_argument('--label', required=True, help='where this run happens; it is written into the result')
        parser.add_argument('--samples', type=int, default=20, help='requests of each group')
        parser.add_argument('--concurrency', type=int, default=4)
        parser.add_argument('--json', default=os.path.join(tempfile.gettempdir(), 'public-api-load.json'),
                            help='the result; PATH.hashes is written beside it')

    def handle(self, **options):
        path = options['json']
        try:
            if os.path.exists(path):
                os.remove(path)  # an earlier result must never pass for this run's
            result = load.run(options['target'], options['label'], options['samples'], options['concurrency'],
                              path + '.hashes')
            with open(path, 'w', encoding='utf-8') as handle:
                json.dump(result, handle, indent=2)
        except SetupError as error:
            self.stderr.write(f'load run not trusted: {error}')
            raise SystemExit(2) from None
        except Exception as error:
            # The type only: a message can hold what a request sent.
            self.stderr.write(f'load run not trusted: {type(error).__name__}')
            raise SystemExit(2) from None
        for name, gate in result['gates'].items():
            self.stdout.write(f'gate {name}: {"passed" if gate["passed"] else "FAILED"}')
        self.stdout.write(f'label={result["label"]} result={path}')
        if not result['passed']:
            raise SystemExit(1)
