import logging
import traceback

from django.http import HttpResponse
from django.utils import timezone, translation
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.negotiation import BaseContentNegotiation, DefaultContentNegotiation
from rest_framework.renderers import JSONRenderer
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api import anonymous_case, preview, sharing
from api.throttling import ReportDraftThrottle, ShareViewThrottle
from api.views import ApiView, AskedLanguageMixin, ReceivedCaseMixin, SharedCaseMixin, _asked_language, _currency_fields
from metrics.record import record
from reports.report import render_pdf
from reports.status import report_status

logger = logging.getLogger(__name__)


class DraftContentNegotiation(BaseContentNegotiation):
    """PDF success bypasses DRF rendering; all API errors remain JSON."""

    def select_parser(self, request, parsers):
        return DefaultContentNegotiation().select_parser(request, parsers)

    def select_renderer(self, request, renderers, format_suffix=None):
        renderer = renderers[0]
        return renderer, renderer.media_type


@method_decorator(never_cache, name='dispatch')
class DraftReportView(AskedLanguageMixin, ApiView):
    renderer_classes = [JSONRenderer]
    content_negotiation_class = DraftContentNegotiation
    permission_classes = [AllowAny]
    throttle_classes = [ReportDraftThrottle]

    def get(self, request):
        case_id = request.query_params.get('case_id')
        if not case_id:
            return Response({'detail': 'case_id is required.'}, status=400)
        case = anonymous_case.get(request, decorate=False)
        if case is None:
            body = {'detail': 'There is no current case.', 'case': None}
            if anonymous_case.is_expired(request):
                body['code'] = 'expired'
            return Response(body, status=404)
        if case['id'] != case_id:
            return Response({'detail': 'That case is no longer the current one.',
                             'case': {**anonymous_case.decorate_case(case), **_currency_fields(case)}}, status=409)
        response = draft_pdf_response(request, case)
        if response.status_code == 200:
            record('pdf_downloaded', locale=_asked_language(request), request=request)
        return response


def draft_pdf_response(request, case):
    """Preview, status check and PDF for a case dict, as the draft report endpoints answer it."""
    try:
        with translation.override(_asked_language(request)):
            if report_status(case) != 'draft':
                raise ValueError()
            body = preview.preview(case, offer_prompt=False)
            if body['status'] != 'available':
                return Response({'status': body['status'], 'reason': body.get('reason')}, status=409)
            pdf = render_pdf(case, body)
    except Exception as error:
        logger.error('Draft report failed: %s\n%s', type(error).__name__,
                     ''.join(traceback.format_tb(error.__traceback__)))
        return Response({'detail': 'The draft report is unavailable.'}, status=503)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = (
        f'attachment; filename="mawareeth-draft-{timezone.now().date().isoformat()}.pdf"')
    response['Cache-Control'] = 'no-store'
    return response


@method_decorator(never_cache, name='dispatch')
class SharedReportView(SharedCaseMixin, ApiView):
    renderer_classes = [JSONRenderer]
    content_negotiation_class = DraftContentNegotiation
    throttle_classes = [ShareViewThrottle, ReportDraftThrottle]

    def post(self, request):
        share, case, error = self.shared(request)
        if error:
            return error
        response = draft_pdf_response(request, case)
        if response.status_code == 200:
            sharing.audit(share, request.user, 'report_downloaded')
            record('pdf_downloaded', locale=_asked_language(request), request=request)
        return response


@method_decorator(never_cache, name='dispatch')
class ReceivedReportView(ReceivedCaseMixin, ApiView):
    renderer_classes = [JSONRenderer]
    content_negotiation_class = DraftContentNegotiation
    throttle_classes = [ShareViewThrottle, ReportDraftThrottle]

    def post(self, request, id):
        invite, case, error = self.received(request, id)
        if error:
            return error
        response = draft_pdf_response(request, case)
        if response.status_code == 200:
            sharing.audit(invite, request.user, 'report_downloaded', subject='invite')
            record('pdf_downloaded', locale=_asked_language(request), request=request)
        return response
