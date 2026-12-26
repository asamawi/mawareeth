"""The preset registry: discovers version files and decides which versions may be listed or executed.

Layout: `<root>/<iso2>/<YYYY-MM-DD>.toml` (immutable rule data) with an owner checklist beside it,
`<YYYY-MM-DD>.checklist.toml`. Unchecked fixtures live in `<root>/testing/<iso2>/` and count only when
`allow_unchecked` is set. Rule data goes unchanged to `engine.parse_preset`; this module adds no schema of its own.
"""
import datetime
import functools
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from engine import rule_set as engine_rules
from engine.contracts import ContractError

ISO2_RE = re.compile(r'^[a-z]{2}$')
VERSION_FILE_RE = re.compile(r'^(\d{4}-\d{2}-\d{2})\.toml$')
CHECKLIST_FILE_RE = re.compile(r'^(\d{4}-\d{2}-\d{2})\.checklist\.toml$')
REQUIRED_TOPICS = ('unborn_child', 'simultaneous_deaths', 'killer_bar', 'apostate_bar', 'difference_of_religion',
                   'no_heir_outcome')
REVIEW_KEYS = ('reviewed_by', 'reviewed_on')


@dataclass(frozen=True)
class PresetVersion:
    id: str
    version: str
    rule_set: object
    preset: dict
    beta: bool
    fixture: bool


@dataclass(frozen=True)
class _Candidate:
    version: PresetVersion
    checklist: object  # parsed checklist dict, None when absent, or the string reason when unreadable
    path: str


def _date(value):
    """A TOML date or an ISO string as a `datetime.date`, otherwise None."""
    if isinstance(value, datetime.datetime):
        return None
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


GAP_PROVISION = 'gap_provision'


def citation_problems(preset):
    """Messages naming each citation key that fails, for a preset dict (`engine.parse_preset` input).

    Every rule key needs a citation, no key may fall outside the rule and setting schemas except the reserved
    `gap_provision`, and `gap_provision` must be a statute citation (it gives context only, never a share).
    A setting declares what a Country covers (a refusal is not a legal position), so it may be cited but needs no
    citation. `applies_from` is the exception: the date a question names must be cited."""
    citations = preset.get('citations', {})
    known = (*engine_rules.ALL_RULE_SCHEMA, *engine_rules.SETTING_SCHEMA)
    problems = [f'{key}: has no citation' for key in engine_rules.RULE_SCHEMA if key not in citations]
    problems += [f'{key}: has no citation' for key in engine_rules.BEQUEST_KEYS
                 if key in preset.get('rules', {}) and key not in citations]
    if 'applies_from' in preset.get('settings', {}) and 'applies_from' not in citations:
        problems.append('applies_from: has no citation')
    problems += [f'{key}: is not a rule or setting key' for key in citations if key not in known and key != GAP_PROVISION]
    provision = citations.get(GAP_PROVISION)
    if provision is not None and not (isinstance(provision, dict) and 'statute_id' in provision):
        problems.append(f'{GAP_PROVISION}: must be a statute citation')
    return problems


def _gate_failures(candidate, today):
    """Why a checklist-backed version fails the go-live gate on `today`: a list of reasons, empty when it passes."""
    preset, checklist = candidate.version.preset, candidate.checklist
    failures = []
    citations = preset['citations']
    checks = checklist.get('checks', [])
    blockers = checklist.get('blockers', [])
    if not isinstance(checks, list) or not all(isinstance(c, dict) for c in checks):
        return ['checklist: checks must be an array of tables']
    if not isinstance(blockers, list) or not all(isinstance(b, dict) for b in blockers):
        return ['checklist: blockers must be an array of tables']

    def passed(key, outcome):
        """The latest owner+official check dated on or before today decides; ties must all agree."""
        dated = [(_date(c.get('checked_on')), c.get('outcome')) for c in checks
                 if c.get('key') == key and c.get('evidence') == 'official' and c.get('checked_by') == 'owner']
        dated = [(when, got) for when, got in dated if when is not None and when <= today]
        if not dated:
            return False
        latest = max(when for when, _ in dated)
        return all(got == outcome for when, got in dated if when == latest)

    default_rules = engine_rules.school_rule_set(preset['default_school']).rules
    failures.extend(citation_problems(preset))
    for key in (*engine_rules.ALL_RULE_SCHEMA, *engine_rules.SETTING_SCHEMA):
        citation = citations.get(key)
        if citation is None:
            continue
        elif 'gap_school' in citation:
            if key in engine_rules.BEQUEST_KEYS:
                failures.append(f'{key}: a bequest rule cannot rest on the default school, which has no bequest')
            elif citation['gap_school'] != preset['default_school']:
                failures.append(f'{key}: gap_school is not the default school')
            elif key in engine_rules.RULE_SCHEMA and candidate.version.rule_set.rules[key] != default_rules[key]:
                failures.append(f'{key}: gap-cited value differs from the default school')
            elif not passed(key, 'gap_fallback'):
                failures.append(f'{key}: no passed owner check for the gap fallback')
        elif (_date(citation.get('checked_on')) or datetime.date.max) > today:
            failures.append(f'{key}: citation is dated after today')
        elif not passed(key, 'approved'):
            failures.append(f'{key}: no passed owner check')
    provision = citations.get(GAP_PROVISION)
    if isinstance(provision, dict) and 'statute_id' in provision:
        if (_date(provision.get('checked_on')) or datetime.date.max) > today:
            failures.append(f'{GAP_PROVISION}: citation is dated after today')
        elif not passed(GAP_PROVISION, 'approved'):
            failures.append(f'{GAP_PROVISION}: no passed owner check')
    for topic in REQUIRED_TOPICS:
        if not passed(topic, 'approved'):
            failures.append(f'{topic}: no passed owner check')
    for blocker in blockers:
        name = blocker.get('id', '?')
        ref = blocker.get('citation')
        cited = citations.get(ref) if isinstance(ref, str) else None
        resolved = _date(blocker.get('resolved_on'))
        if (blocker.get('status') != 'closed' or not _text(blocker.get('source'))
                or resolved is None or resolved > today or not isinstance(cited, dict) or 'statute_id' not in cited):
            failures.append(f'blocker {name}: not closed with source, date and statute citation')
    return failures


class Registry:
    def __init__(self, root, testing_root=None, allow_unchecked=False):
        self.root = Path(root)
        self.allow_unchecked = bool(allow_unchecked)
        self.testing_root = Path(testing_root) if testing_root is not None else self.root / 'testing'
        self._load_problems = []
        self._candidates = {}
        self._scan(self.root, fixture=False)
        if self.allow_unchecked:
            self._scan(self.testing_root, fixture=True)

    def _problem(self, path, reason):
        self._load_problems.append((str(path), reason))

    def _scan(self, base, fixture):
        if not base.is_dir():
            return
        for directory in sorted(p for p in base.iterdir() if p.is_dir() and ISO2_RE.fullmatch(p.name)):
            files = sorted(p for p in directory.iterdir() if p.is_file())
            for path in files:
                match = VERSION_FILE_RE.match(path.name)
                if match:
                    self._load(path, directory.name, match.group(1), fixture)
                elif CHECKLIST_FILE_RE.match(path.name):
                    if not fixture and CHECKLIST_FILE_RE.match(path.name).group(1) + '.toml' not in {f.name for f in files}:
                        self._problem(path, 'checklist has no version file')
                else:
                    self._problem(path, 'stray file name')

    def _load(self, path, iso2, date, fixture):
        try:
            with open(path, 'rb') as handle:
                data = tomllib.load(handle)
            for key in REVIEW_KEYS:
                data.setdefault(key, None)
            if data.get('id') != iso2:
                raise ValueError(f'file id {data.get("id")!r} does not match the path id {iso2!r}')
            if data.get('version') != date:
                raise ValueError(f'file version {data.get("version")!r} does not match the path date {date!r}')
            rule_set = engine_rules.parse_preset(data)
        except (OSError, ValueError, ContractError) as error:  # tomllib.TOMLDecodeError is a ValueError
            self._problem(path, f'unusable version file: {error}')
            return
        checklist = None
        if not fixture:
            checklist_path = path.with_name(f'{date}.checklist.toml')
            if checklist_path.is_file():
                try:
                    with open(checklist_path, 'rb') as handle:
                        checklist = tomllib.load(handle)
                except (OSError, ValueError) as error:
                    checklist = f'unreadable checklist: {error}'
        key = (iso2, date)
        if key in self._candidates:
            self._problem(path, 'duplicate preset version')
            return
        version = PresetVersion(iso2, date, rule_set, data, data['reviewed_by'] is None, fixture)
        self._candidates[key] = _Candidate(version, checklist, str(path))

    def _status(self, today):
        """(eligible versions by (id, version), problems) on `today`. Fixtures are eligible without a checklist."""
        eligible, problems = {}, list(self._load_problems)
        for key, candidate in self._candidates.items():
            if candidate.version.fixture:
                eligible[key] = candidate.version
                continue
            checklist = candidate.checklist
            if checklist is None:
                continue
            if isinstance(checklist, str):
                problems.append((candidate.path, checklist))
            elif checklist.get('registered') is not True:
                if 'registered' in checklist and checklist['registered'] is not False:
                    problems.append((candidate.path, 'checklist: registered must be a boolean'))
            else:
                failures = _gate_failures(candidate, today)
                if failures:
                    problems.extend((candidate.path, f'registered but not eligible: {why}') for why in failures)
                else:
                    eligible[key] = candidate.version
        return eligible, tuple(problems)

    @property
    def problems(self):
        return self.problems_on(_today())

    def problems_on(self, today):
        return self._status(today)[1]

    def _resolvable(self, today):
        today_text = today.isoformat()
        return {key: v for key, v in self._status(today)[0].items() if key[1] <= today_text}

    def choices(self, today):
        """The current version of each preset id: the newest eligible one not dated after `today`."""
        current = {}
        for (iso2, version), item in self._resolvable(today).items():
            if iso2 not in current or version > current[iso2].version:
                current[iso2] = item
        return [current[iso2] for iso2 in sorted(current)]

    def newer(self, preset_id, version, today):
        """The current version of `preset_id` when it is later than `version`, else None."""
        current = next((item for item in self.choices(today) if item.id == preset_id), None)
        return current if current is not None and current.version > version else None

    def resolve(self, preset_id, version, today):
        item = self._resolvable(today).get((preset_id, version))
        if item is None:
            raise ContractError('preset_unavailable', f'preset {preset_id}@{version} is not available')
        return item

    def rule_set(self, preset_id, version, today):
        """The RuleSet of an exact version, or None when it is not available."""
        item = self._resolvable(today).get((preset_id, version))
        return None if item is None else item.rule_set

    def basis_presets(self, today):
        return {key: item.rule_set.school for key, item in self._resolvable(today).items()}


def _today():
    from django.utils import timezone
    return timezone.localdate()


@functools.lru_cache(maxsize=None)
def _build(root, allow_unchecked):
    return Registry(root, allow_unchecked=allow_unchecked)


def default_registry():
    from django.conf import settings
    return _build(str(Path(settings.BASE_DIR) / 'presets'), bool(settings.PRESETS_ALLOW_UNCHECKED))


def choices():
    return default_registry().choices(_today())


def newer(preset_id, preset_version):
    return default_registry().newer(preset_id, preset_version, _today())


def resolve(preset_id, version):
    return default_registry().resolve(preset_id, version, _today())


def rule_set(preset_id, version):
    return default_registry().rule_set(preset_id, version, _today())


def basis_presets():
    return default_registry().basis_presets(_today())
