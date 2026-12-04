from django.contrib.auth.decorators import login_not_required
from django.shortcuts import render
from django.utils import translation
from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
@login_not_required
def moved(request, *args, **kwargs):
	"""Every retired calculation page: one plain "This page has moved" answer, whoever asks and whatever the id.

	It never looks up the Calculation, so it cannot reveal whether one exists, and it computes nothing."""
	language = translation.get_language() or 'en'
	return render(request, 'calc/moved.html', {'cases_url': f'/{language}/cases/'}, status=410)
