import datetime
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, override_settings

from engine.contracts import ContractError, resolve_basis
from mawareeth.tests import load_settings_module
from engine import rule_set as engine_rules
from presets import registry as reg
from presets.registry import Registry

TODAY = datetime.date(2026, 7, 1)
RULES = tuple(engine_rules.RULE_SCHEMA)
TOPICS = reg.REQUIRED_TOPICS
BEQUEST = {'bequest_method': '"two_pass"', 'bequest_lines': '"sons"', 'bequest_son_line_depth': '"unlimited"',
           'bequest_daughter_line_depth': '1', 'bequest_ancestor_blocking': '"own_descendants"',
           'bequest_excluded_if_heir': 'true', 'bequest_cap': '"one_third"', 'bequest_split': '"male_double"',
           'bequest_offsets': '"credit_and_top_up"', 'bequest_competing': '"proportional"'}
SCRIPT = Path(settings.BASE_DIR) / 'scripts' / 'check_preset_immutability.py'


def version_text(iso2='xa', version='2026-01-01', gap=True, reviewed=False, rules=''):
    cites = '\n'.join(
        f'{k} = {{ gap_school = "hanbali" }}' if gap else
        f'{k} = {{ statute_id = "law", article = "1", checked_on = "2026-01-01" }}' for k in RULES)
    review = 'reviewed_by = "Dr A"\nreviewed_on = "2026-05-01"\n' if reviewed else ''
    return (f'schema_version = 1\nid = "{iso2}"\nversion = "{version}"\ndefault_school = "hanbali"\n'
            f'default_currency = "SAR"\n{review}\n[settings]\n\n[rules]\n{rules}\n[citations]\n{cites}\n')


def checklist_text(gap=True, registered=True, skip=(), evidence='official', by='owner', blockers='', outcome=None):
    out = [f'registered = {str(registered).lower()}']
    for key in (*RULES, *TOPICS):
        if key in skip:
            continue
        o = outcome or ('approved' if key in TOPICS or not gap else 'gap_fallback')
        out.append(f'[[checks]]\nkey = "{key}"\nevidence = "{evidence}"\nchecked_by = "{by}"\noutcome = "{o}"\n'
                   f'checked_on = 2026-06-01\n')
    out.append(blockers)
    return '\n'.join(out)


def blocker(source='s', resolved='2026-06-02', citation='radd_position', raw=False):
    lines = ['[[blockers]]', 'id = "a"', 'status = "closed"']
    if source is not None:
        lines.append(f'source = "{source}"')
    if resolved is not None:
        lines.append(f'resolved_on = {resolved}')
    if citation is not None:
        lines.append(f'citation = {citation if raw else chr(34) + citation + chr(34)}')
    return '\n'.join(lines) + '\n'


def extra_check(outcome, when):
    return ('\n[[checks]]\nkey = "radd_position"\nevidence = "official"\nchecked_by = "owner"\n'
            f'outcome = "{outcome}"\nchecked_on = {when}\n')


class RegistryCase(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def put(self, text, iso2='xa', version='2026-01-01', checklist=None, testing=False, name=None):
        base = self.root / 'testing' / iso2 if testing else self.root / iso2
        base.mkdir(parents=True, exist_ok=True)
        (base / (name or f'{version}.toml')).write_text(text, encoding='utf-8')
        if checklist is not None:
            (base / f'{version}.checklist.toml').write_text(checklist, encoding='utf-8')

    def registry(self, **kw):
        return Registry(self.root, **kw)

    def unavailable(self, registry, iso2='xa', version='2026-01-01', today=TODAY):
        with self.assertRaises(ContractError) as cm:
            registry.resolve(iso2, version, today)
        self.assertEqual(cm.exception.code, 'preset_unavailable')

    def test_eligible_current(self):
        self.put(version_text(), checklist=checklist_text())
        r = self.registry()
        self.assertEqual(r.problems_on(TODAY), ())
        self.assertEqual([(c.id, c.version) for c in r.choices(TODAY)], [('xa', '2026-01-01')])
        item = r.resolve('xa', '2026-01-01', TODAY)
        self.assertEqual((item.rule_set.preset_id, item.rule_set.preset_version), ('xa', '2026-01-01'))
        self.assertEqual((item.rule_set.school, item.rule_set.default_currency), ('hanbali', 'SAR'))
        self.assertTrue(item.beta)
        self.assertEqual(r.basis_presets(TODAY), {('xa', '2026-01-01'): 'hanbali'})
        basis = {'kind': 'country', 'preset_id': 'xa', 'preset_version': '2026-01-01'}
        self.assertEqual(resolve_basis(basis, r.basis_presets(TODAY)).school, 'hanbali')

    def test_a_registered_date_of_death_needs_a_citation(self):
        text = version_text().replace('[settings]\n', '[settings]\napplies_from = "2019-07-02"\n')
        self.put(text, checklist=checklist_text())
        r = self.registry()
        self.unavailable(r)
        self.assertIn('registered but not eligible: applies_from: has no citation',
                      [why for _path, why in r.problems_on(TODAY)])
        cited = text + 'applies_from = { statute_id = "law", article = "1", checked_on = "2026-01-01" }\n'
        check = ('\n[[checks]]\nkey = "applies_from"\nevidence = "official"\nchecked_by = "owner"\n'
                 'outcome = "approved"\nchecked_on = 2026-06-01\n')
        self.put(cited, checklist=checklist_text() + check)
        r = self.registry()
        self.assertEqual(r.problems_on(TODAY), ())
        r.resolve('xa', '2026-01-01', TODAY)

    def test_reviewed_version_is_not_beta(self):
        self.put(version_text(reviewed=True), checklist=checklist_text())
        self.assertFalse(self.registry().resolve('xa', '2026-01-01', TODAY).beta)

    def test_newer_eligible_hides_older_from_choices_only(self):
        for v in ('2026-01-01', '2026-06-01'):
            self.put(version_text(version=v), version=v, checklist=checklist_text())
        r = self.registry()
        self.assertEqual([c.version for c in r.choices(TODAY)], ['2026-06-01'])
        self.assertEqual(r.resolve('xa', '2026-01-01', TODAY).version, '2026-01-01')
        self.assertEqual(r.basis_presets(TODAY), {('xa', '2026-01-01'): 'hanbali', ('xa', '2026-06-01'): 'hanbali'})

    def test_newer_skips_later_ineligible_and_future_versions(self):
        self.put(version_text(), checklist=checklist_text())
        self.put(version_text(version='2026-03-01'), version='2026-03-01', checklist=checklist_text())
        # Already effective, but the checklist does not register it: it never counts as newer.
        self.put(version_text(version='2026-05-01'), version='2026-05-01', checklist=checklist_text(registered=False))
        self.put(version_text(version='2027-01-01'), version='2027-01-01', checklist=checklist_text())
        r = self.registry()
        self.assertEqual(r.newer('xa', '2026-01-01', TODAY).version, '2026-03-01')
        self.assertIsNone(r.newer('xa', '2026-03-01', TODAY))
        self.assertIsNone(r.newer('xa', '2026-05-01', TODAY))
        self.assertIsNone(r.newer('zz', '2026-01-01', TODAY))

    def test_future_dated_is_unavailable_and_boundary_is_today(self):
        self.put(version_text(version='2026-07-02'), version='2026-07-02', checklist=checklist_text())
        self.put(version_text(version='2026-07-01'), version='2026-07-01', checklist=checklist_text())
        r = self.registry()
        self.unavailable(r, version='2026-07-02')
        self.assertEqual([c.version for c in r.choices(TODAY)], ['2026-07-01'])
        self.assertEqual(r.resolve('xa', '2026-07-01', TODAY).version, '2026-07-01')
        self.assertEqual(r.choices(datetime.date(2026, 6, 30)), [])

    def test_future_version_never_replaces_the_current_one(self):
        self.put(version_text(), checklist=checklist_text())
        self.put(version_text(version='2027-01-01'), version='2027-01-01', checklist=checklist_text())
        self.assertEqual([c.version for c in self.registry().choices(TODAY)], ['2026-01-01'])

    def test_unchecked_or_unregistered_is_unavailable_without_problems(self):
        self.put(version_text())
        self.put(version_text(version='2026-02-01'), version='2026-02-01', checklist=checklist_text(registered=False))
        r = self.registry()
        self.assertEqual(r.choices(TODAY), [])
        self.unavailable(r)
        self.unavailable(r, version='2026-02-01')
        self.assertEqual(r.problems_on(TODAY), ())

    def assertRegisteredFails(self, text, checklist):
        self.put(text, checklist=checklist)
        r = self.registry()
        self.assertEqual(r.choices(TODAY), [])
        self.unavailable(r)
        self.assertEqual(r.basis_presets(TODAY), {})
        self.assertTrue(r.problems_on(TODAY))

    def test_each_gate_check_fails_on_its_own(self):
        cases = {
            'missing topic': (version_text(), checklist_text(skip=('killer_bar',))),
            'missing rule check': (version_text(), checklist_text(skip=('radd_position',))),
            'unofficial evidence': (version_text(), checklist_text(evidence='ai')),
            'non-owner': (version_text(), checklist_text(by='ai')),
            'gap rule without fallback outcome': (version_text(), checklist_text(outcome='approved')),
            'statute rule with fallback outcome': (version_text(gap=False), checklist_text(gap=True)),
            'open blocker': (version_text(), checklist_text(
                blockers='[[blockers]]\nid = "apostasy"\nstatus = "open"\n')),
            'closed blocker without source': (version_text(gap=False), checklist_text(gap=False, blockers=blocker(source=None))),
            'closed blocker without resolved_on': (version_text(gap=False), checklist_text(gap=False, blockers=blocker(resolved=None))),
            'closed blocker resolved in the future': (version_text(gap=False), checklist_text(
                gap=False, blockers=blocker(resolved='2026-08-01'))),
            'closed blocker without citation': (version_text(gap=False), checklist_text(gap=False, blockers=blocker(citation=None))),
            'closed blocker with array citation': (version_text(gap=False), checklist_text(
                gap=False, blockers=blocker(citation='["radd_position"]', raw=True))),
            'closed blocker with table citation': (version_text(gap=False), checklist_text(
                gap=False, blockers=blocker(citation='{ a = 1 }', raw=True))),
            'closed blocker citing a gap': (version_text(), checklist_text(blockers=blocker())),
            'later owner check with another outcome': (version_text(), checklist_text() + (
                '\n[[checks]]\nkey = "radd_position"\nevidence = "official"\nchecked_by = "owner"\n'
                'outcome = "approved"\nchecked_on = 2026-06-15\n')),
            'gap-cited value differs from the default school': (
                version_text(rules='radd_position = "radd_later_scholars"\n'), checklist_text()),
            'statute citation dated after today': (
                version_text(gap=False).replace('"2026-01-01" }', '"2026-09-01" }', 1), checklist_text(gap=False)),
            'future-dated check': (version_text(), checklist_text().replace('2026-06-01', '2026-08-01')),
        }
        for name, (text, checklist) in cases.items():
            with self.subTest(name):
                self._tmp.cleanup()
                self._tmp = tempfile.TemporaryDirectory()
                self.root = Path(self._tmp.name)
                self.assertRegisteredFails(text, checklist)

    def test_uncited_rule_key_and_gap_school_mismatch(self):
        missing = version_text().replace('mushtaraka = { gap_school = "hanbali" }\n', '')
        self.assertRegisteredFails(missing, checklist_text())
        self._tmp.cleanup()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        other = version_text().replace('radd_position = { gap_school = "hanbali" }', 'radd_position = { gap_school = "hanafi" }')
        self.assertRegisteredFails(other, checklist_text())

    def test_new_rule_keys_need_a_citation_and_an_owner_check(self):
        for key in ('akdariyya', 'spouse_radd'):
            for name, (text, checklist) in {
                    'uncited': (version_text().replace(f'{key} = {{ gap_school = "hanbali" }}\n', ''), checklist_text()),
                    'unchecked': (version_text(), checklist_text(skip=(key,)))}.items():
                with self.subTest(key=key, case=name):
                    self._tmp.cleanup()
                    self._tmp = tempfile.TemporaryDirectory()
                    self.root = Path(self._tmp.name)
                    self.assertRegisteredFails(text, checklist)

    def bequest_text(self, cited='statute', skip=()):
        statute = '{ statute_id = "law", article = "1", checked_on = "2026-01-01" }'
        rows = {k: v for k, v in BEQUEST.items() if k not in skip}
        text = version_text(rules=''.join(f'{k} = {v}\n' for k, v in rows.items()))
        cites = ''.join(f'{k} = {statute if cited == "statute" else "{ gap_school = \"hanbali\" }"}\n' for k in rows)
        return text + cites

    def bequest_checklist(self, outcome='approved', skip=()):
        extra = ''.join(f'[[checks]]\nkey = "{k}"\nevidence = "official"\nchecked_by = "owner"\n'
                        f'outcome = "{outcome}"\nchecked_on = 2026-06-01\n\n' for k in BEQUEST if k not in skip)
        return checklist_text() + '\n' + extra

    def test_bequest_keys_are_gated_like_any_rule_key(self):
        self.put(self.bequest_text(), checklist=self.bequest_checklist())
        r = self.registry()
        self.assertEqual(r.problems_on(TODAY), ())
        item = r.resolve('xa', '2026-01-01', TODAY)
        self.assertEqual(item.rule_set.bequest['bequest_method'], 'two_pass')
        self.assertEqual(item.rule_set.bequest['bequest_son_line_depth'], 'unlimited')

    def test_a_bequest_key_without_an_owner_check_fails(self):
        self.assertRegisteredFails(self.bequest_text(), self.bequest_checklist(skip=('bequest_cap',)))

    def test_a_gap_cited_bequest_key_fails(self):
        self.assertRegisteredFails(self.bequest_text(cited='gap'), self.bequest_checklist(outcome='gap_fallback'))
        self.assertTrue(any('bequest rule cannot rest on the default school' in why
                            for _path, why in self.registry().problems_on(TODAY)))

    def test_a_partial_bequest_set_is_an_unusable_version_file(self):
        self.put(self.bequest_text(skip=('bequest_cap',)), checklist=self.bequest_checklist(skip=('bequest_cap',)))
        r = self.registry()
        self.unavailable(r)
        self.assertTrue(any('unusable version file' in why for _path, why in r.problems_on(TODAY)))

    def test_citation_problems_know_the_bequest_keys(self):
        cite = {'statute_id': 'law', 'article': '1', 'checked_on': '2026-01-01'}
        citations = {**{k: {'gap_school': 'hanbali'} for k in RULES}, 'bequest_cap': cite}
        self.assertEqual(reg.citation_problems({'rules': {'bequest_cap': 'one_third'}, 'citations': citations}), [])
        self.assertEqual(reg.citation_problems({'rules': {'bequest_cap': 'one_third'}, 'citations': {
            k: v for k, v in citations.items() if k != 'bequest_cap'}}), ['bequest_cap: has no citation'])

    def test_citation_problems_name_each_failing_key(self):
        def preset(**citations):
            return {'citations': {**{k: {'gap_school': 'hanbali'} for k in RULES}, **citations}}
        self.assertEqual(reg.citation_problems(preset()), [])
        self.assertEqual(reg.citation_problems(preset(foo={'gap_school': 'hanbali'})),
                         ['foo: is not a rule or setting key'])
        self.assertEqual(reg.citation_problems(preset(gap_provision={'gap_school': 'hanbali'})),
                         ['gap_provision: must be a statute citation'])
        self.assertEqual(reg.citation_problems(preset(gap_provision={'statute_id': 'law', 'article': '1',
                                                                      'checked_on': '2026-01-01'})), [])
        missing = preset()
        del missing['citations']['mushtaraka']
        self.assertEqual(reg.citation_problems(missing), ['mushtaraka: has no citation'])

    def test_the_gate_rejects_unknown_keys_and_a_gap_provision_that_is_not_a_statute(self):
        provision = 'gap_provision = { statute_id = "law", article = "1", checked_on = "2026-01-01" }' + chr(10)
        approved = (chr(10) + '[[checks]]' + chr(10) + 'key = "gap_provision"' + chr(10) + 'evidence = "official"' + chr(10)
                    + 'checked_by = "owner"' + chr(10) + 'outcome = "approved"' + chr(10) + 'checked_on = 2026-06-01' + chr(10))
        for name, (text, checklist) in {
                'unknown key': (version_text() + 'foo = { gap_school = "hanbali" }' + chr(10), checklist_text()),
                'gap-cited provision': (version_text() + 'gap_provision = { gap_school = "hanbali" }' + chr(10), checklist_text() + approved),
                'provision without an owner check': (version_text() + provision, checklist_text()),
                'provision dated after today': (version_text() + provision.replace('2026-01-01', '2026-09-01'),
                                                checklist_text() + approved)}.items():
            with self.subTest(name):
                self._tmp.cleanup()
                self._tmp = tempfile.TemporaryDirectory()
                self.root = Path(self._tmp.name)
                self.assertRegisteredFails(text, checklist)
        self._tmp.cleanup()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.put(version_text() + provision.replace('2026-01-01', '2026-09-01'), checklist=checklist_text() + approved)
        self.assertTrue(any('gap_provision: citation is dated after today' in str(m) for m in self.registry().problems_on(TODAY)))
        self._tmp.cleanup()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.put(version_text() + provision, checklist=checklist_text() + approved)
        self.assertEqual(self.registry().resolve('xa', '2026-01-01', TODAY).id, 'xa')

    def test_every_version_file_in_the_repo_cites_every_rule_with_a_known_statute_term(self):
        import i18n
        root = Path(settings.BASE_DIR) / 'presets'
        files = [f for f in sorted(root.rglob('*.toml')) if reg.VERSION_FILE_RE.match(f.name)]
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.relative_to(root).as_posix()):
                preset = tomllib.loads(path.read_text(encoding='utf-8'))
                self.assertEqual(reg.citation_problems(preset), [])
                for key, citation in preset['citations'].items():
                    if 'statute_id' in citation:
                        for locale in i18n.published_codes():
                            self.assertIn(f"statute.{citation['statute_id']}", i18n.catalog(locale).terms,
                                          f'{key} cites a statute with no term in {locale}')

    def test_closed_blocker_with_statute_citation_passes(self):
        text = version_text(gap=False)
        blockers = ('[[blockers]]\nid = "a"\nstatus = "closed"\nsource = "s"\nresolved_on = 2026-06-02\n'
                    'citation = "radd_position"\n')
        self.put(text, checklist=checklist_text(gap=False, blockers=blockers))
        self.assertEqual(self.registry().resolve('xa', '2026-01-01', TODAY).id, 'xa')

    def test_malformed_files_are_excluded_and_recorded(self):
        self.put(version_text(iso2='xb'), iso2='xa', checklist=checklist_text())             # id differs from path
        self.put(version_text(version='2026-03-01'), version='2026-01-01', iso2='xc')        # date differs
        self.put('not = [toml', iso2='xd')
        self.put(version_text(iso2='xe').replace('default_school = "hanbali"', 'default_school = "nope"'), iso2='xe')
        self.put(version_text(), name='notes.txt')
        r = self.registry()
        self.assertEqual(r.choices(TODAY), [])
        self.assertEqual(len(r.problems_on(TODAY)), 5)
        for iso2 in ('xa', 'xc', 'xd', 'xe'):
            self.unavailable(r, iso2=iso2)

    def test_malformed_checklist_is_a_problem_not_a_pass(self):
        self.put(version_text(), checklist='registered = true\n[[checks\n')
        r = self.registry()
        self.unavailable(r)
        self.assertTrue(r.problems_on(TODAY))

    def test_unknown_or_bad_ids_are_invalid_basis(self):
        r = self.registry()
        for basis in ({'kind': 'country', 'preset_id': 'X1', 'preset_version': '2026-01-01'},
                      {'kind': 'country', 'preset_id': 'xa', 'preset_version': '2026-13-01'}):
            with self.assertRaises(ContractError) as cm:
                resolve_basis(basis, r.basis_presets(TODAY))
            self.assertEqual(cm.exception.code, 'invalid_basis')
        with self.assertRaises(ContractError) as cm:
            resolve_basis({'kind': 'country', 'preset_id': 'x1'[:0] + 'xa', 'preset_version': '2026-01-01'}, {})
        self.assertEqual(cm.exception.code, 'preset_unavailable')

    def test_fixture_flag(self):
        self.put(version_text(iso2='zz'), iso2='zz', testing=True)
        off, on = self.registry(), self.registry(allow_unchecked=True)
        self.assertEqual(off.choices(TODAY), [])
        self.unavailable(off, iso2='zz')
        self.assertEqual([c.id for c in on.choices(TODAY)], ['zz'])
        item = on.resolve('zz', '2026-01-01', TODAY)
        self.assertTrue(item.beta and item.fixture)

    def test_resolve_cannot_bypass_listing_rules(self):
        self.put(version_text(), checklist=checklist_text(registered=False))
        self.unavailable(self.registry())

    def test_real_repo_has_no_problems_and_lists_only_the_registered_versions_in_production(self):
        r = Registry(Path(settings.BASE_DIR) / 'presets')
        self.assertEqual(r.problems, ())
        self.assertEqual(r.choices(TODAY), [])
        self.assertEqual(r.basis_presets(TODAY), {})
        with patch.object(settings, 'PRESETS_ALLOW_UNCHECKED', False):
            reg._build.cache_clear()
            live = [('ae', '2024-10-14'), ('dz', '2005-06-22'), ('eg', '2017-12-31'), ('jo', '2019-07-02'), ('lb', '2025-05-01'),
                    ('ma', '2021-07-29'), ('sa', '2025-02-21')]
            self.assertEqual([(c.id, c.version) for c in reg.choices()], live)
            # the earlier Saudi version still resolves for the cases pinned to it
            self.assertEqual(sorted(reg.basis_presets()), sorted([*live, ('sa', '2022-06-17')]))

    def test_later_owner_check_with_the_expected_outcome_wins(self):
        earlier = extra_check('approved', '2026-05-01')
        extra = ('\n[[checks]]\nkey = "radd_position"\nevidence = "official"\nchecked_by = "owner"\n'
                 'outcome = "gap_fallback"\nchecked_on = 2026-06-15\n')
        self.put(version_text(), checklist=checklist_text() + earlier + extra)
        self.assertEqual(self.registry().resolve('xa', '2026-01-01', TODAY).id, 'xa')

    def test_module_wrappers_with_the_fixture_flag(self):
        with override_settings(PRESETS_ALLOW_UNCHECKED=True):
            reg._build.cache_clear()
            self.addCleanup(reg._build.cache_clear)
            self.assertIn(('zz', '2026-01-01'), reg.basis_presets())
            self.assertEqual([c.id for c in reg.choices()], ['ae', 'dz', 'eg', 'jo', 'lb', 'ma', 'sa', 'zy', 'zz'])
            self.assertEqual(reg.resolve('zz', '2026-01-01').id, 'zz')

    def test_real_fixture_parses_when_allowed(self):
        r = Registry(Path(settings.BASE_DIR) / 'presets', allow_unchecked=True)
        self.assertEqual(r.problems, ())
        item = r.resolve('zz', '2026-01-01', datetime.date(2026, 1, 1))
        self.assertEqual(item.rule_set.school, 'hanbali')


class SettingsGuardTests(SimpleTestCase):
    def test_flag_refused_in_production_only(self):
        with self.assertRaises(ImproperlyConfigured):
            load_settings_module({'PRESETS_ALLOW_UNCHECKED': 'true'})
        self.assertTrue(load_settings_module({'DJANGO_ENV': 'development',
                                              'PRESETS_ALLOW_UNCHECKED': 'true'}).PRESETS_ALLOW_UNCHECKED)
        self.assertFalse(load_settings_module({}).PRESETS_ALLOW_UNCHECKED)


class ImmutabilityScriptTests(SimpleTestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        self.file = self.repo / 'presets' / 'xa' / '2026-01-01.toml'
        self.file.parent.mkdir(parents=True)
        self.file.write_text(version_text(), encoding='utf-8')
        self.git('init', '-q')
        self.git('add', '.')
        self.git('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'base')

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.repo, check=True, capture_output=True)

    def run_script(self):
        result = subprocess.run([sys.executable, str(SCRIPT), 'HEAD', '--root', str(self.repo)],
                                capture_output=True, text=True)
        return result.returncode, result.stdout

    def test_unchanged_passes(self):
        self.assertEqual(self.run_script()[0], 0)

    def test_edited_rule_fails_and_names_file(self):
        self.file.write_text(version_text(rules='radd_position = "radd"\n'), encoding='utf-8')
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn('presets/xa/2026-01-01.toml', out)

    def test_paired_review_passes_single_fails(self):
        self.file.write_text(version_text(reviewed=True), encoding='utf-8')
        self.assertEqual(self.run_script()[0], 0)
        self.file.write_text(version_text().replace('default_currency', 'reviewed_by = "A"\ndefault_currency'),
                             encoding='utf-8')
        self.assertEqual(self.run_script()[0], 1)

    def test_delete_fails_and_new_file_passes(self):
        new = self.repo / 'presets' / 'xa' / '2026-02-01.toml'
        new.write_text(version_text(version='2026-02-01'), encoding='utf-8')
        self.assertEqual(self.run_script()[0], 0)
        self.file.unlink()
        self.assertEqual(self.run_script()[0], 1)

    def commit_checklist(self, text):
        path = self.repo / 'presets' / 'xa' / '2026-01-01.checklist.toml'
        path.write_text(text, encoding='utf-8')
        self.git('add', '.')
        self.git('-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'checklist')
        return path

    def test_registered_checklist_must_stay_registered(self):
        path = self.commit_checklist('registered = true\n')
        self.assertEqual(self.run_script()[0], 0)
        path.write_text('registered = false\n', encoding='utf-8')
        self.assertEqual(self.run_script()[0], 1)
        path.unlink()
        self.assertEqual(self.run_script()[0], 1)

    def test_unregistered_checklist_is_free(self):
        path = self.commit_checklist('registered = false\n')
        path.unlink()
        self.assertEqual(self.run_script()[0], 0)
