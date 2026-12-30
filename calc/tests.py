import re
from unittest import mock

from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.test import TestCase, TransactionTestCase, Client
from django.utils import translation
from calc.models import *
from django.contrib.auth.models import User
from django.urls import resolve, reverse

from calc import schools
from . import views
from mawareeth.urls import calc_patterns


class PersonTestCase(TestCase):

    def setUp(self):
        Person.objects.create(sex='M',first_name='Father')
        Person.objects.create(sex='M',first_name='Son')

    def test_person_can_add_father(self):
        father = Person.objects.get(first_name="Father")
        son = Person.objects.get(first_name="Son")
        self.assertIs(son.add_father(father), father)
        self.assertIs(son.parents.male, father)


class CalculationTestCase(TestCase):

    def setUp(self):
        user1 = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        user2 = User.objects.create_user('sandra', 'bullock@missconj.com', 'sandrapassword')
        calc1 = Calculation.objects.create(name='calc1', user=user1)
        calc2 = Calculation.objects.create(name='calc2', user=user2)
        deceased = Deceased.objects.create(first_name="Deceased", last_name="test", sex="M",estate="1000",calc=calc1)
        father = Father.objects.create(first_name="Father", last_name="test", sex="M", calc=calc1)
        calc1.add_father(father)
        mother = Mother.objects.create(first_name="Mother", last_name="test", sex="F", calc=calc1)
        calc1.add_mother(mother)

    def test_delete_calc(self):
        calc = Calculation.objects.get(name="calc1")
        expected = (10, {'calc.Calculation': 1, 'calc.Deceased': 1, 'calc.Marriage': 1, 'calc.Father': 1, 'calc.Mother': 1, 'calc.Heir': 2, 'calc.Person': 3})
        result = calc.delete()
        self.assertEqual(result, expected)


# Pinned on purpose: dropping or renaming a retired route must fail a test, not shrink it.
RETIRED_ROUTES = {
    'index': 'calc/',
    'new': 'new/',
    'detail': '<int:pk>/',
    'delete': '<int:pk>/delete/',
    'deceased': '<int:calc_id>/deceased',
    'deceased_delete': '<int:pk>/deceased_delete',
    'deceased_update': '<int:pk>/deceased_update',
    'calc_update': '<int:pk>/calc_update',
    'mother': '<int:calc_id>/mother',
    'heir_delete': '<int:pk>/heir_delete',
    'heir_update': '<int:pk>/heir_update',
    'father': '<int:calc_id>/father',
    'husband': '<int:calc_id>/husband',
    'wife': '<int:calc_id>/wife',
    'daughter': '<int:calc_id>/daughter',
    'son': '<int:calc_id>/son',
    'brother': '<int:calc_id>/bother',
    'sister': '<int:calc_id>/sister',
    'grandFather': '<int:calc_id>/grandFather',
    'grandMother': '<int:calc_id>/grandMother',
    'sonOfSon': '<int:calc_id>/sonOfSon',
    'daughterOfSon': '<int:calc_id>/daughterOfSon',
    'paternalSister': '<int:calc_id>/paternalSister',
    'paternalBrother': '<int:calc_id>/paternalBrother',
    'maternalSister': '<int:calc_id>/maternalSister',
    'maternalBrother': '<int:calc_id>/maternalBrother',
    'sonOfBrother': '<int:calc_id>/sonOfBrother',
    'sonOfPaternalBrother': '<int:calc_id>/sonOfPaternalBrother',
    'uncle': '<int:calc_id>/uncle',
    'paternalUncle': '<int:calc_id>/paternalUncle',
    'sonOfUncle': '<int:calc_id>/sonOfUncle',
    'sonOfPaternalUncle': '<int:calc_id>/sonOfPaternalUncle',
    'results': '<int:pk>/results/',
    'new_results': '<int:pk>/new-results/',
    'error': 'error/',
}


def calc_route_names():
    """Every name in the `calc` URL namespace, with the kwargs its path takes."""
    names = {}
    for pattern in calc_patterns[0]:
        names[pattern.name] = {key: 1 for key in pattern.pattern.converters}
    return names


class RetiredLegacyRouteTests(TestCase):
    """Every legacy calculation page answers one 410 moved page and never reads the Calculation table."""

    TEXTS = {'en': 'This page has moved', 'ar': 'انتقلت هذه الصفحة', 'fr': 'Cette page a déménagé'}

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user('owner', password='x')
        self.other = User.objects.create_user('other', password='x')
        self.calc = Calculation.objects.create(name='secret case name', user=self.owner)
        Deceased.objects.create(first_name='D', last_name='L', sex='M', estate=1000, calc=self.calc)

    def snapshot(self):
        return (
            sorted(Calculation.objects.values_list('pk', 'name', 'user_id')),
            sorted(Person.objects.non_polymorphic().values_list('pk', 'first_name', 'last_name')),
        )

    def clients(self):
        owner = Client(enforce_csrf_checks=True)
        owner.force_login(self.owner)
        other = Client(enforce_csrf_checks=True)
        other.force_login(self.other)
        return (('guest', Client(enforce_csrf_checks=True)), ('owner', owner), ('other', other))

    def test_every_calc_route_name_is_covered_by_this_test(self):
        self.assertEqual({p.name: str(p.pattern) for p in calc_patterns[0]}, RETIRED_ROUTES)
        self.assertEqual(len(calc_patterns[0]), len(RETIRED_ROUTES))
        for pattern in calc_patterns[0]:
            self.assertIs(pattern.callback, views.moved, pattern.name)

    def test_the_chinese_page_carries_the_language_tag_and_links_by_code(self):
        response = self.client.get('/zh/calc/', secure=True)
        self.assertEqual(response.status_code, 410)
        self.assertContains(response, '<html lang="zh-Hans" dir="ltr">', status_code=410)
        self.assertContains(response, 'href="/zh/cases/"', status_code=410)

    def test_every_route_answers_410_for_everyone_without_touching_calculations(self):
        before = self.snapshot()
        for name, kwargs in calc_route_names().items():
            for language in ('en', 'ar', 'fr'):
                bodies = {}
                for pk in (self.calc.pk, self.calc.pk + 99999):
                    with translation.override(language):
                        url = reverse(f'calc:{name}', kwargs={key: pk for key in kwargs})
                    for who, client in self.clients():
                        for method in ('get', 'post', 'head'):
                            with self.subTest(route=name, language=language, who=who, method=method, pk=pk):
                                with CaptureQueriesContext(connection) as queries:
                                    response = getattr(client, method)(url, secure=True)
                                self.assertEqual(response.status_code, 410)
                                self.assertNotIn('Location', response)
                                self.assertTemplateUsed(response, 'calc/moved.html')
                                self.assertFalse([q for q in queries.captured_queries if 'calc_calculation' in q['sql']])
                                if method == 'head':
                                    continue
                                text = response.content.decode()
                                self.assertIn(self.TEXTS[language], text)
                                self.assertIn(f'href="/{language}/cases/"', text)
                                self.assertIn(f'lang="{language}"', text)
                                self.assertNotIn('secret case name', text)
                                bodies.setdefault((who, method), set()).add(text)
                for (who, method), texts in bodies.items():
                    with self.subTest(route=name, language=language, who=who, method=method):
                        self.assertEqual(len(texts), 1, 'existing and missing ids must look the same')
        self.assertEqual(self.snapshot(), before)

    def test_page_is_standalone_and_rtl_for_arabic(self):
        response = self.client.get('/ar/1/results/', secure=True)
        self.assertTemplateUsed(response, 'calc/moved.html')
        self.assertContains(response, 'dir="rtl"', status_code=410)
        self.assertNotContains(response, '<script', status_code=410)
        self.assertNotContains(response, 'http', status_code=410)
        self.assertNotIn('Content-Security-Policy', response)


class LegacyAccountRoutesTests(TestCase):

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user('owner', password='x')

    def test_profile_redirects_to_account_with_query_for_guest_and_user(self):
        for signed_in in (False, True):
            for language in ('ar', 'en', 'fr'):
                client = Client()
                if signed_in:
                    client.force_login(self.owner)
                with self.subTest(language=language, signed_in=signed_in):
                    response = client.get(f'/{language}/profile/?x=1', secure=True)
                    self.assertRedirects(response, f'/{language}/account/?x=1', fetch_redirect_response=False)

    def test_profile_does_not_accept_writes(self):
        self.client.force_login(self.owner)
        response = self.client.post('/en/profile/', {'username': 'hacked'}, secure=True)
        self.assertIn(response.status_code, (403, 405))
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.username, 'owner')

    def test_login_redirect_settings_are_literal_paths_to_existing_routes(self):
        self.assertTrue(settings.LOGIN_REDIRECT_URL.startswith('/'))
        self.assertTrue(settings.LOGOUT_REDIRECT_URL.startswith('/'))
        self.assertEqual(settings.LOGIN_REDIRECT_URL, reverse('my_cases'))

    def test_default_sign_in_target_uses_cookie_language(self):
        for language in ('ar', 'en', 'fr', 'unknown'):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
            with self.subTest(language=language):
                response = self.client.get(settings.LOGIN_REDIRECT_URL, secure=True)
                expected = language if language != 'unknown' else settings.LANGUAGE_CODE
                self.assertRedirects(response, f'/{expected}/cases/', fetch_redirect_response=False)

    def test_logout_lands_on_the_site_root(self):
        for signed_in in (False, True):
            client = Client()
            if signed_in:
                client.force_login(self.owner)
            with self.subTest(signed_in=signed_in):
                response = client.post(reverse('logout'), secure=True)
                self.assertRedirects(response, '/', fetch_redirect_response=False)
                self.assertNotIn('_auth_user_id', client.session)

    def test_language_switch_works_when_logged_out(self):
        response = self.client.post(reverse('set_language'), {'language': 'en', 'next': '/en/'}, secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/en/')
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, 'en')

    def test_language_switch_redirects_to_translated_path(self):
        # next= carries a language-prefixed path: the redirect lands on the same path under the new prefix.
        response = self.client.post(reverse('set_language'), {'language': 'fr', 'next': '/ar/calc/'}, secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/fr/calc/')
        self.assertEqual(response.cookies[settings.LANGUAGE_COOKIE_NAME].value, 'fr')

    def test_health_and_social_login_are_exempt_from_login(self):
        urls = [reverse(name) for name in ('ops-live', 'ops-ready', 'ops-release')]
        urls.append(reverse('social:begin', args=['linkedin-openidconnect']))
        urls.append(reverse('social:complete', args=['linkedin-openidconnect']))
        for url in urls:
            with self.subTest(url=url):
                self.assertIs(resolve(url).func.login_required, False)

    def test_admin_sends_anonymous_to_admin_login(self):
        response = self.client.get(reverse('admin:index'), secure=True)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response['Location'].startswith(reverse('admin:login')), response['Location'])

    def test_null_owner_case_is_open_in_admin(self):
        calc = Calculation.objects.create(name='legacy', user=None)
        self.client.force_login(User.objects.create_superuser('root', password='x'))
        response = self.client.get(reverse('admin:calc_calculation_change', args=[calc.pk]), secure=True)
        self.assertEqual(response.status_code, 200)

    def test_no_surviving_template_loads_google_analytics(self):
        roots = [Path(settings.BASE_DIR) / name for name in ('calc/templates', 'reports/templates', 'templates')]
        files = [f for root in roots if root.is_dir() for f in root.rglob('*') if f.is_file()]
        self.assertTrue(files)
        for f in files:
            text = f.read_text(encoding='utf-8', errors='ignore')
            with self.subTest(template=str(f)):
                self.assertNotIn('googletagmanager', text)
                self.assertNotIn('gtag(', text)


class ErrorPageTests(TestCase):

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user('owner', password='x')

    def test_guest_404_has_home_link_only(self):
        response = self.client.get('/en/no-such-page/', secure=True)
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertTemplateNotUsed(response, 'calc/base.html')
        self.assertContains(response, 'Page not found', status_code=404)
        self.assertContains(response, 'href="/en/"', status_code=404)
        self.assertNotContains(response, 'href="/en/cases/"', status_code=404)
        self.assertNotContains(response, 'my calculations', status_code=404)

    def test_signed_in_404_links_to_my_cases(self):
        self.client.force_login(self.owner)
        for language in ('ar', 'en', 'fr'):
            with self.subTest(language=language):
                response = self.client.get(f'/{language}/no-such-page/', secure=True)
                self.assertContains(response, f'href="/{language}/cases/"', status_code=404)
                self.assertContains(response, f'href="/{language}/"', status_code=404)
                self.assertNotContains(response, 'my calculations', status_code=404)
                self.assertContains(response, f'lang="{language}"', status_code=404)

    def test_404_is_translated(self):
        expected = {'ar': 'الصفحة غير موجودة', 'fr': 'Page introuvable'}
        for language, text in expected.items():
            with self.subTest(language=language):
                response = self.client.get(f'/{language}/no-such-page/', secure=True)
                self.assertContains(response, text, status_code=404)
        self.assertContains(self.client.get('/ar/no-such-page/', secure=True), 'dir="rtl"', status_code=404)

    def get_500(self, language):
        self.client.raise_request_exception = False
        with mock.patch('calc.views.render', side_effect=RuntimeError('secret detail')):
            return self.client.get(f'/{language}/1/results/', secure=True)

    def test_500_uses_standalone_page(self):
        response = self.get_500('en')
        self.assertEqual(response.status_code, 500)
        self.assertTemplateUsed(response, '500.html')
        self.assertTemplateNotUsed(response, 'calc/base.html')
        self.assertContains(response, 'Something went wrong', status_code=500)
        self.assertContains(response, 'dir="ltr"', status_code=500)
        self.assertNotContains(response, 'secret detail', status_code=500)

    def test_500_is_translated_and_right_to_left(self):
        response = self.get_500('ar')
        self.assertContains(response, 'حدث خطأ ما', status_code=500)
        self.assertContains(response, 'dir="rtl"', status_code=500)
        self.assertContains(self.get_500('fr'), 'Une erreur est survenue', status_code=500)


class TemplateTagTests(TestCase):

    def test_compiled_catalogs_have_no_empty_translations(self):
        # msgfmt leaves untranslated entries out of the .mo, but the scripts used
        # here to compile catalogs (no msgfmt on the dev box) have copied empty
        # msgstrs in. gettext then returns "" and the page renders blank text
        # instead of falling back to the msgid.
        import gettext
        for mo in sorted(Path(settings.BASE_DIR, 'locale').glob('*/LC_MESSAGES/django.mo')):
            with open(mo, 'rb') as handle:
                catalog = gettext.GNUTranslations(handle)._catalog
            empty = sorted(str(k) for k, v in catalog.items() if k and v == '')
            self.assertEqual(empty, [], f'{mo}: empty translations would render as blank text')

    def test_compiled_catalogs_match_po_files(self):
        import gettext
        import polib
        base = Path(settings.BASE_DIR, 'locale')
        for po_path in sorted(base.glob('*/LC_MESSAGES/django.po')):
            mo_path = po_path.with_suffix('.mo')
            locale = po_path.parent.parent.name
            if not mo_path.exists():
                self.fail(f'{mo_path}: .mo is missing — run manage.py compile_catalog')
            po = polib.pofile(str(po_path))
            expected = {
                e.msgid: e.msgstr
                for e in po
                if e.msgstr and 'fuzzy' not in e.flags and not e.obsolete
            }
            expected.update({
                (e.msgid, index): text
                for e in po
                if 'fuzzy' not in e.flags and not e.obsolete
                for index, text in e.msgstr_plural.items()
            })
            with open(mo_path, 'rb') as fh:
                catalog = gettext.GNUTranslations(fh)._catalog
            for msgid, msgstr in expected.items():
                with self.subTest(locale=locale, msgid=str(msgid)[:50]):
                    self.assertEqual(catalog.get(msgid), msgstr,
                        f'{mo_path.name}: .mo is stale for {msgid!r}')

    def test_no_template_tag_spans_lines(self):
        # Django only recognises a tag on one line; a split one is printed as
        # literal text on the page.
        split_tag = re.compile(r'\{%((?!%\}).)*\n|\{\{((?!\}\}).)*\n|\{#((?!#\}).)*\n', re.S)
        templates = [p for p in Path(settings.BASE_DIR).glob('*/templates/**/*') if p.is_file()]
        self.assertGreater(len(templates), 2)
        for path in templates:
            with self.subTest(template=str(path)):
                self.assertIsNone(split_tag.search(path.read_text(encoding='utf-8')))

    def test_retired_django_public_routes_are_gone(self):
        # The export owns these at the site root; with no export they are plain 404s, not loops.
        for path in ('/en/', '/en/about/', '/en/terms/', '/en/privacy/', '/en/signup/', '/fr/signup/'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path, secure=True).status_code, 404)

    def test_login_redirect_uses_cookie_language_for_signed_in_visitors(self):
        self.client.force_login(User.objects.create_user('someone', password='x'))
        for language in ('ar', 'en', 'fr'):
            with self.subTest(language=language):
                self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
                response = self.client.get(reverse('login') + '?next=/en/', secure=True)
                self.assertRedirects(response, f'/{language}/login/?next=%2Fen%2F', fetch_redirect_response=False)

HEIR_SEX = {
    Father: 'M', Mother: 'F', Husband: 'M', Wife: 'F', Daughter: 'F', Son: 'M',
    Brother: 'M', Sister: 'F', GrandFather: 'M', GrandMother: 'F', MaternalGrandMother: 'F', SonOfSon: 'M',
    DaughterOfSon: 'F', PaternalSister: 'F', PaternalBrother: 'M', MaternalSister: 'F',
    MaternalBrother: 'M', SonOfBrother: 'M', SonOfPaternalBrother: 'M', Uncle: 'M',
    PaternalUncle: 'M', SonOfUncle: 'M', SonOfPaternalUncle: 'M',
}
ESTATE = 7000


def build_case(deceased_sex, heir_types, estate=ESTATE):
    """Create a case with one heir per entry of `heir_types`, in that order."""
    user, _created = User.objects.get_or_create(username='fixture-owner')
    calc = Calculation.objects.create(name='case', user=user)
    Deceased.objects.create(first_name='Deceased', sex=deceased_sex, estate=estate, calc=calc)
    heirs = [cls.objects.create(first_name=cls.__name__, sex=HEIR_SEX[cls], calc=calc) for cls in heir_types]
    return calc, heirs


class ProofLabelTests(TestCase):
    def test_every_code_has_a_label_in_every_language(self):
        import i18n
        from calc.proof import VOCABULARY, label
        for lang in i18n.published_codes():
            labels = []
            for kind, codes in VOCABULARY.items():
                for code in codes:
                    with self.subTest(f'{lang}: {kind}.{code}'):
                        segment = 'quran_' + code.replace(':', '_') if kind == 'verse' else code
                        with translation.override(lang):
                            text = label(kind, code)
                        self.assertTrue(text)
                        self.assertEqual(text, i18n.catalog(lang).terms[f'proof.{kind}.{segment}'].text)
                        labels.append(text)
            self.assertEqual(len(set(labels)), len(labels), 'two codes share one label')

    def test_labels_follow_the_active_language(self):
        from calc.proof import label
        with translation.override('en'):
            english = label('rule', 'blocked')
        with translation.override('ar'):
            arabic = label('rule', 'blocked')
        self.assertNotEqual(english, arabic)
        self.assertIsNone(label('rule', None))


# Successive inheritance fixtures keep person identity explicit across layers.


# A later death: person identity stays explicit across the layers.
def build_layer(parent, earlier, sex, heir_types, links=(), order=2):
    calc, heirs = build_case(sex, heir_types, estate=999999)
    calc.parent = parent
    calc.save()
    death = calc.deceased_set.get()
    death.heir = earlier
    death.death_order = order
    death.save()
    for index, person in links:
        heirs[index].same_person = person
        heirs[index].save()
    return calc, heirs


class ManasikhatTests(TestCase):
    def fixture(self, third=False, reverse=False):
        root, heirs = build_case('M', [Son, Son, Wife] if reverse else [Wife, Son, Son], estate=101)
        w, s1, s2 = (heirs[2], heirs[0], heirs[1]) if reverse else heirs
        second, later = build_layer(root, s1, 'M', [Mother, Brother], [(0, w), (1, s2)])
        if third:
            last, newest = build_layer(second, w, 'F', [Son, Mother], [(0, later[1])], order=3)
            return root, (w, s1, s2, newest[1]), (second, last)
        return root, (w, s1, s2), (second,)

    def test_cascade(self):
        root, people, layers = self.fixture(True)
        ids = [root.pk] + [c.pk for c in layers]
        heir_ids = list(Heir.objects.filter(calc_id__in=ids).values_list('pk', flat=True))
        root.delete()
        self.assertFalse(Calculation.objects.filter(pk__in=ids).exists())
        self.assertFalse(Heir.objects.filter(pk__in=heir_ids).exists())
        self.assertFalse(Deceased.objects.filter(calc_id__in=ids).exists())

    def test_layered_reason_is_separate_and_translated(self):
        self.assertNotIn(schools.MANASIKHAT_UNSUPPORTED, schools.REASONS)
        texts = []
        for language in ('ar', 'en', 'fr'):
            with translation.override(language):
                texts.append(schools.UnsupportedCase(schools.MANASIKHAT_UNSUPPORTED).message)
        self.assertEqual(len(set(texts)), 3)
        self.assertTrue(all('?' not in text for text in texts))


class SignupContinuationTests(TestCase):
    def test_old_auth_urls_keep_query(self):
        for path, target in [('/accounts/login/', '/en/login/'),
                             ('/accounts/password_reset/', '/en/password-reset/'),
                             ('/accounts/password_change/', '/en/password-change/'),
                             ('/accounts/password_change/done/', '/en/password-change/'),
                             ('/accounts/password_reset/done/', '/en/password-reset/'),
                             ('/accounts/reset/done/', '/en/login/')]:
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = 'en'
            response = self.client.get(path + '?next=%2Fen%2Fresults%2F&extra=1', secure=True)
            self.assertRedirects(response, target + '?next=%2Fen%2Fresults%2F&extra=1', fetch_redirect_response=False)

    def test_old_confirm_moves_path_parameters_to_query(self):
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = 'fr'
        response = self.client.get('/accounts/reset/abc/token/?next=x', secure=True)
        self.assertRedirects(response, '/fr/password-reset/confirm/?next=x&uid=abc&token=token', fetch_redirect_response=False)

    def test_legacy_calc_url_is_moved_not_a_login_redirect(self):
        response = self.client.get('/en/calc/', secure=True)
        self.assertEqual(response.status_code, 410)
        self.assertNotIn('Location', response)


class ChildMotherTests(TransactionTestCase):
    """The mother of a son or daughter is optional, and each child is linked to one marriage."""

    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user('owner', password='x')

    def make_case(self, wives=2):
        calc = Calculation.objects.create(name='case', user=self.owner)
        deceased = Deceased.objects.create(first_name='D', last_name='L', sex='M', estate=1000, calc=calc)
        made = []
        for index in range(wives):
            wife = Wife.objects.create(first_name=f'Wife{index}', last_name='L', sex='F', calc=calc)
            calc.add_wife(wife)
            made.append(wife)
        return calc, deceased, made

    def add(self, kind, calc, deceased, mother):
        cls = Son if kind == 'son' else Daughter
        child = cls.objects.create(first_name='A', last_name='B', sex='M' if kind == 'son' else 'F', calc=calc)
        getattr(deceased, f'add_{kind}')(child, mother=mother, father=deceased)
        child.save()
        return child

    def test_blank_mother_adds_one_child_without_a_mother(self):
        for kind in ('son', 'daughter'):
            with self.subTest(kind=kind):
                calc, deceased, _wives = self.make_case()
                child = self.add(kind, calc, deceased, None)
                self.assertIsNone(child.parents.female)

    def test_two_children_without_a_mother_share_one_link(self):
        calc, deceased, _wives = self.make_case()
        first = self.add('son', calc, deceased, None)
        second = self.add('daughter', calc, deceased, None)
        self.assertEqual(first.parents_id, second.parents_id)

    def test_chosen_mother_is_stored(self):
        for kind in ('son', 'daughter'):
            with self.subTest(kind=kind):
                calc, deceased, wives = self.make_case()
                child = self.add(kind, calc, deceased, wives[1])
                self.assertEqual(child.parents.female_id, wives[1].pk)


class PasswordChangeRedirectTests(TestCase):
    def test_languages_query_and_unknown_fallback(self):
        from django.test import RequestFactory
        from mawareeth.web_views import auth_redirect
        for language in ('ar', 'en', 'fr', 'unknown'):
            request = RequestFactory().get('/accounts/password_change/?extra=1')
            response = auth_redirect(request, page='password-change', lang=language)
            expected = language if language in ('ar', 'en', 'fr') else 'en'
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response['Location'], f'/{expected}/password-change/?extra=1')
        for language in ('ar', 'en', 'fr'):
            self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = language
            for suffix in ('', 'done/'):
                response = self.client.get('/accounts/password_change/' + suffix + '?extra=1', secure=True)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response['Location'], f'/{language}/password-change/?extra=1')
