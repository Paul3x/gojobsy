# gojobsy.views.py
from django.contrib import messages
from django.core.cache import cache
from django.shortcuts import redirect, render

from ai_outsourced.query import AIQueryError, save_user_input, split_label
from ai_outsourced.query import query as ai_query_function
from locations.utils import get_client_ip
from services.models import JobType

from .forms import QueryForm

SESSION_INPUT = 'ai_user_input'
SESSION_MATCHES = 'ai_matches'

# AI searches are paid API calls: limit them per visitor IP.
AI_QUERY_LIMIT = 10
AI_QUERY_WINDOW = 10 * 60  # seconds


def _over_ai_limit(request):
    """Count this search; True if the visitor is over the limit."""
    key = f'ai_queries:{get_client_ip(request)}'
    cache.add(key, 0, AI_QUERY_WINDOW)
    try:
        count = cache.incr(key)
    except ValueError:  # window expired
        cache.set(key, 1, AI_QUERY_WINDOW)
        count = 1
    return count > AI_QUERY_LIMIT


def index(request):
    """The home page for GoJobsy."""
    return ai_query(request)


def _render_home(request, form=None, matches=None):
    return render(request, 'gojobsy/index.html', {
        'form': form or QueryForm(),
        'matches': matches or [],
    })


def _get_last_query(request):
    return request.session.get(SESSION_INPUT, ''), request.session.get(SESSION_MATCHES, [])


def _clear_last_query(request):
    request.session.pop(SESSION_INPUT, None)
    request.session.pop(SESSION_MATCHES, None)


def _find_job_type(label):
    category, job_type = split_label(label)
    return JobType.objects.filter(
        name=job_type, category__name=category, is_visible=True, category__is_visible=True,
    ).first()


def ai_query(request):
    if request.method != 'POST':
        return _render_home(request)

    action = request.POST.get('response', '')

    if action == 'query':
        form = QueryForm(request.POST)
        if not form.is_valid():
            return _render_home(request, form)
        user_input = form.cleaned_data['user_input']
        if _over_ai_limit(request):
            messages.warning(request, "You've searched a lot in a short time. Please wait a few minutes, "
                                      "or browse all services.")
            return _render_home(request, form)
        try:
            matches = ai_query_function(user_input)
        except AIQueryError as e:
            messages.error(request, e.user_message)
            return _render_home(request, form)

        request.session[SESSION_INPUT] = user_input
        request.session[SESSION_MATCHES] = matches
        if not matches:
            save_user_input(user_input, None, None, matches=[])
            messages.info(request, "We couldn't match that to a service. Try rewording it, or choose from the list.")
        return _render_home(request, form, matches)

    user_input, matches = _get_last_query(request)

    if action.startswith('pick-'):
        # The index comes from the client, so only trust it as a position in our own session list.
        try:
            label = matches[int(action.removeprefix('pick-'))]
        except (ValueError, IndexError):
            return redirect('gojobsy:index')
        _clear_last_query(request)
        save_user_input(user_input, label, True, matches=matches)
        job_type = _find_job_type(label)
        if job_type is None:
            messages.warning(request, f'"{label}" is not available right now, please choose from the list.')
            return redirect('services:list_service_providers')
        return redirect('services:list_service_providers_preselected', job_type_id=job_type.id)

    if action in ('no-retry', 'no-proceed'):
        _clear_last_query(request)
        if user_input:
            save_user_input(user_input, matches[0] if matches else None, False, matches=matches)
        if action == 'no-proceed':
            return redirect('services:list_service_providers')
        return _render_home(request)

    return redirect('gojobsy:index')
