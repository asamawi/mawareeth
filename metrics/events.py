"""The registry of product events: one entry per event, the single place a count may come from.

Views call `metrics.record.record(code, ...)` for a `wired` event. A `planned` event is
documented for its owner epic and has no producer yet.
"""

WIRED = 'wired'
PLANNED = 'planned'

# Copied, not imported: metrics never imports the engine (engine.contracts.codes.BASIS_KINDS).
BASIS_KINDS = ('compare', 'school', 'country')

BASE_DIMENSIONS = ('day', 'locale', 'country')
BASIS_DIMENSIONS = BASE_DIMENSIONS + ('basis_kind', 'basis_id')

# Dedup scopes: none (every success counts), case (once per Case), case_locale (once per Case per Locale).
DEDUP_NONE = 'none'
DEDUP_CASE = 'case'
DEDUP_CASE_LOCALE = 'case_locale'

EVENTS = {
    'case_started': {
        'trigger': 'A new Case is created and the request answers 201. Opening a saved Case does not count.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_CASE, 'status': WIRED,
    },
    'first_preview_with_shares': {
        'trigger': 'The first preview of a started Case that answers 200 with status available.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_CASE, 'status': WIRED,
    },
    'full_results_opened': {
        'trigger': 'A preview requested by the results page (view=results) answers 200 with status available.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': WIRED,
    },
    'pdf_downloaded': {
        'trigger': 'A draft, shared or received report answers 200 with the PDF.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': WIRED,
    },
    'case_saved': {
        'trigger': 'A Case is saved by the person (200/201, or a new Saved case after a conflict). Autosave never counts.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': WIRED,
    },
    'basis_chosen': {
        'trigger': 'A set_basis command succeeds. The kind and value come from the new Basis: a school code, a preset id, or compare with no value.',
        'dimensions': BASIS_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': WIRED,
    },
    'locale_used': {
        'trigger': 'The first available preview of a started Case in a Locale; once per Case per Locale.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_CASE_LOCALE, 'status': WIRED,
    },
    'ticket_opened': {
        'trigger': 'A support Ticket is opened.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': PLANNED, 'owner_epic': 13,
    },
    'ticket_first_reply': {
        'trigger': 'The first staff reply is sent on a Ticket.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': PLANNED, 'owner_epic': 13,
    },
    'api_call': {
        'trigger': 'A public API call is admitted (counted apart from billable usage).',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': WIRED,
    },
    'mcp_call': {
        'trigger': 'An MCP tool call is admitted (counted apart from billable usage).',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': PLANNED, 'owner_epic': 20,
    },
    'prefill_opened': {
        'trigger': 'A prefilled link\'s confirm page is first shown or, failing that, the link is redeemed; once per link.',
        'dimensions': BASE_DIMENSIONS, 'dedup': DEDUP_NONE, 'status': WIRED,
    },
}
