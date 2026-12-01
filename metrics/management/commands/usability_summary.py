import csv
from statistics import median

from django.core.management.base import BaseCommand, CommandError

COLUMNS = ['pack_version', 'release', 'session_date', 'participant_code', 'script_language', 'device',
           'input_method', 'attempt_status', 'assisted', 'assistance_count', 'action_count', 'elapsed_seconds',
           'undo_count', 'refused_or_error_count', 'deviations', 'notes']
INT_COLUMNS = ('assistance_count', 'action_count', 'elapsed_seconds', 'undo_count', 'refused_or_error_count')
CHOICES = {'attempt_status': ('completed', 'unfinished'), 'assisted': ('yes', 'no'), 'script_language': ('ar', 'en')}
TARGET_SECONDS = 180
MAX_SECONDS = 600
TARGET_ACTIONS = 5
CLOSING = 'Small moderated sample: not a statistical result and not a production baseline.'


def _median(values):
    if not values:
        return 'n/a'
    value = median(values)
    return str(int(value)) if value == int(value) else f'{value:.1f}'


class Command(BaseCommand):
    help = 'Score a filled five-Heir usability recording sheet. Never drops or merges attempts.'

    def add_arguments(self, parser):
        parser.add_argument('csv_path')

    def handle(self, *args, **options):
        rows = self.read(options['csv_path'])
        if not rows:
            self.stdout.write('No attempts recorded.')
            self.stdout.write(CLOSING)
            return
        for number, row in rows:
            self.stdout.write(
                f"Row {number}: pack {row['pack_version']} release={row['release']} date={row['session_date']} "
                f"{row['participant_code']} {row['script_language']} "
                f"{row['attempt_status']} assisted={row['assisted']} actions={row['action_count']} "
                f"seconds={row['elapsed_seconds']}")
        versions = []
        for _, row in rows:
            if row['pack_version'] not in versions:
                versions.append(row['pack_version'])
        for version in versions:
            self.summarise(version, [row for _, row in rows if row['pack_version'] == version])
        self.stdout.write(CLOSING)

    def read(self, path):
        try:
            handle = open(path, newline='', encoding='utf-8-sig')
        except OSError as error:
            raise CommandError(f'Cannot read {path}: {error.strerror}')
        rows = []
        with handle:
            reader = csv.reader(handle, strict=True)
            try:
                header = next(reader, None)
                if header is None or [h.strip() for h in header] != COLUMNS:
                    raise CommandError('Wrong header. Expected columns: ' + ','.join(COLUMNS))
                for values in reader:
                    number = reader.line_num
                    if not any(v.strip() for v in values):
                        continue
                    rows.append((number, self.parse(number, values)))
            except (csv.Error, UnicodeError) as error:
                raise CommandError(f'Line {reader.line_num}: cannot read the sheet ({error})')
        return rows

    def parse(self, number, values):
        if len(values) != len(COLUMNS):
            raise CommandError(f'Row {number}: expected {len(COLUMNS)} columns, found {len(values)}')
        row = dict(zip(COLUMNS, (v.strip() for v in values)))
        for column in ('pack_version', 'release', 'session_date', 'participant_code'):
            if not row[column]:
                raise CommandError(f'Row {number}, column {column}: required')
        for column, allowed in CHOICES.items():
            if row[column] not in allowed:
                raise CommandError(f"Row {number}, column {column}: '{row[column]}' is not one of "
                                   f"{'|'.join(allowed)}")
        for column in INT_COLUMNS:
            text = row[column]
            if text == '':
                row[column] = None
                continue
            if not text.isascii() or not text.isdigit():
                raise CommandError(f"Row {number}, column {column}: '{text}' is not a whole number")
            row[column] = int(text)
        if row['attempt_status'] == 'completed':
            for column in ('elapsed_seconds', 'action_count'):
                if row[column] is None:
                    raise CommandError(f'Row {number}, column {column}: required for a completed attempt')
            if row['elapsed_seconds'] > MAX_SECONDS:
                raise CommandError(f'Row {number}, column elapsed_seconds: a completed attempt cannot exceed '
                                   f'{MAX_SECONDS} s; record it as unfinished')
        if row['assistance_count'] is not None and (row['assisted'] == 'yes') != (row['assistance_count'] > 0):
            raise CommandError(f'Row {number}, column assisted: must be yes if and only if assistance_count > 0')
        return row

    def summarise(self, version, rows):
        completed = [r for r in rows if r['attempt_status'] == 'completed']
        unfinished = [r for r in rows if r['attempt_status'] == 'unfinished']
        unassisted = [r for r in completed if r['assisted'] == 'no']
        self.stdout.write(f'Pack version {version}')
        self.stdout.write(f'  n: {len(rows)}')
        self.stdout.write(f'  completed: {len(completed)}')
        self.stdout.write(f'  completed unassisted: {len(unassisted)}')
        self.stdout.write(f'  unfinished: {len(unfinished)}')
        self.stdout.write(f"  completed median elapsed_seconds: {_median([r['elapsed_seconds'] for r in completed])}")
        self.stdout.write(f"  completed median action_count: {_median([r['action_count'] for r in completed])}")
        self.stdout.write(f"  unassisted median elapsed_seconds: {_median([r['elapsed_seconds'] for r in unassisted])}")
        self.stdout.write(f"  unassisted median action_count: {_median([r['action_count'] for r in unassisted])}")
        self.stdout.write(f"  completed with {TARGET_ACTIONS} or fewer actions: "
                          f"{sum(1 for r in completed if r['action_count'] <= TARGET_ACTIONS)}")
        if completed:
            under = median([r['elapsed_seconds'] for r in completed]) < TARGET_SECONDS
            self.stdout.write(f"  completed median under {TARGET_SECONDS} s: {'yes' if under else 'no'}")
        else:
            self.stdout.write(f'  completed median under {TARGET_SECONDS} s: n/a')
        if len({r['participant_code'] for r in completed}) < 5:
            self.stdout.write('Fewer than 5 participants completed: SM-1 cannot be assessed.')
