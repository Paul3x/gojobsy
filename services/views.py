# services.views.py
import datetime
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import AppUser
from .forms import JobRequestForm
from .models import (ProviderInfo, FlaggedRequest, JobType, JobRequest, RecurringOption)
from .utils import (get_all_job_categories_sorted, get_job_types_for_category_sorted, get_job_types_for_category_id_sorted)
from django_countries import countries
from locations.utils import (get_zip_to_lat_lon, guess_zip_lat_lon, detect_country, valid_country,
                             distance_unit, distance_between)

logger = logging.getLogger(__name__)


def __check_services(request):
    provider_info = ProviderInfo.objects.filter(owner=request.user).first()
    if provider_info and not provider_info.job_types.exists():
        update_profile_url = reverse('accounts:edit_profile') + '#services'
        messages.info(request, f'Your profile is not associated with providing any services. <a href="{update_profile_url}" class="alert-link">Add Services</a>')

DISTANCE_OPTIONS = [1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 35, 40, 50, 100]  # in the viewer's units
DEFAULT_DISTANCE = 30


def _to_int(value):
    """int(value), or None if it isn't a whole number."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_date(value):
    """The 'YYYY-MM-DD' string if it's a valid date, else None."""
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").strftime("%Y-%m-%d") if value else None
    except ValueError:
        return None


def _distance(address_a, address_b, unit):
    """Distance in `unit`, or None if either address is missing or unlocated."""
    if not (address_a and address_b and address_a.is_address_located() and address_b.is_address_located()):
        return None
    return distance_between(address_a.get_lat_lon(), address_b.get_lat_lon(), unit)


def _same_postal_code(a, b):
    return (a or '').replace(' ', '').upper() == (b or '').replace(' ', '').upper()


def __process_selection_fields(request, needs_location=True):
    """Validated search bar values. With needs_location, the search centres on the typed postal code,
    else the user's own (exact address), else one guessed from their IP."""
    distance = _to_int(request.GET.get('distance'))
    user = request.user
    home = user.address if user.is_authenticated and user.address else None
    # Search bar choice, else primary address -> IP guess -> US. Also sets the units.
    country = valid_country(request.GET.get('country')) or detect_country(request)
    selections = {
        'category_id': _to_int(request.GET.get('category')),
        'job_type_id': _to_int(request.GET.get('job_type')),
        'location': None,
        'use_zip': needs_location,
        'zip_code': (request.GET.get('zip_code') or '').strip() or None,
        'distance': distance if distance in DISTANCE_OPTIONS else DEFAULT_DISTANCE,
        'distance_options': DISTANCE_OPTIONS,
        'country': country,
        'country_options': countries,
        'unit': distance_unit(country),
        'start_date': _to_date(request.GET.get('start_date')),
        'end_date': _to_date(request.GET.get('end_date')),
    }

    if request.GET.get('action') == 'submit':
        if not selections['category_id']:
            messages.warning(request, 'Please select a Job Category and Type first.')
        elif not selections['job_type_id']:
            messages.warning(request, 'Please select a Job Type first.')

    if not needs_location:
        return selections

    if user.is_authenticated and not home:
        update_profile_url = reverse('accounts:edit_profile') + '#address'
        messages.info(request, f'Add your address for more accurate distances. <a href="{update_profile_url}" class="alert-link">Go to Address Book</a>')

    zip_code = selections['zip_code']
    if not zip_code:
        # Pre-fill with the user's own postal code, else a guess from their IP.
        if home and home.postal_code:
            zip_code = home.postal_code
        else:
            selections['location'], zip_code, _ = guess_zip_lat_lon(request)
        selections['zip_code'] = zip_code

    if not zip_code:
        messages.error(request, "Sorry, we couldn't estimate your location, please enter your postal code.")
    elif (home and home.is_address_located() and home.country.code == country
          and _same_postal_code(zip_code, home.postal_code)):
        selections['location'] = home.get_lat_lon()  # exact address beats the postal code centre
    elif not selections['location']:
        logger.debug("Looking for postal code: %s %s", country, zip_code)
        selections['location'] = get_zip_to_lat_lon(zip_code, country)
        if not selections['location']:
            messages.error(request, 'Problem locating that postal code.')

    return selections

def __filter_items_by_distance(items, location, max_distance, unit):
    if not location:
        return []
    
    filtered_items=[]
    for item in items:
        if item.address and item.address.is_address_located():
            item_location = item.address.get_lat_lon()
            if item_location:
                distance = distance_between(location, item_location, unit)
                logger.debug("%.1f %s from item %s to you %s", distance, unit, item_location, location)
                if distance <= max_distance:
                    logger.debug("...within %s %s", max_distance, unit)
                    filtered_items.append([item, distance])

    return filtered_items

def list_service_providers(request, job_type_id=None):
    """List all service requests or those related to a specific job."""
    selections = __process_selection_fields(request)

    # If job_type_id is provided, retrieve the corresponding job
    if job_type_id and not selections['category_id']:
        job = get_object_or_404(JobType, id=job_type_id)
        selections['category_id'] = job.category.id if job else None
        selections['job_type_id'] = job.id if job else None
  
    # get the service providers for the job type
    providers = AppUser.objects.filter(providerinfo__job_types__id=selections['job_type_id']) if selections['job_type_id'] else AppUser.objects.none()
    filtered_providers = __filter_items_by_distance(providers, selections['location'], selections['distance'], selections['unit'])

    context = selections.copy()
    context.update({
        'categories': get_all_job_categories_sorted(),
        'job_types': get_job_types_for_category_sorted(selections['category_id']) if selections['category_id'] else JobType.objects.none(),
        'providers': filtered_providers,
    })

    return render(request, 'services/list_providers.html', context)


@login_required
def list_my_requests(request):
    """List all job requests and the users interested in them."""
    
    selections = __process_selection_fields(request, needs_location=False)

    if selections['job_type_id']:
        if request.user.address_book.exists():
            return redirect('services:create_job_request', job_type_id=selections['job_type_id'])
        update_profile_url = reverse('accounts:edit_profile') + '#address'
        messages.warning(request, f'Add an address first, so helpers know where the job is. <a href="{update_profile_url}" class="alert-link">Go to Address Book</a>')

    # Create a dictionary to map each request to its interested users
    processed_requests = {}
    my_requests = JobRequest.objects.filter(owner=request.user).order_by('job_type')
    for my_request in my_requests:
        processed_requests[my_request] = []

    flagged_requests = FlaggedRequest.objects.filter(job_request__in=my_requests, is_interested=True)
    for flagged_request in flagged_requests:
        distance = _distance(flagged_request.job_request.address, flagged_request.interested_user.address, selections['unit'])
        processed_requests[flagged_request.job_request].append([flagged_request.interested_user, distance])

    context = selections.copy()
    context.update({
        'categories': get_all_job_categories_sorted(),
        'job_types': get_job_types_for_category_sorted(selections['category_id']) if selections['category_id'] else JobType.objects.none(),
        'processed_requests': processed_requests,
    })

    return render(request, 'services/list_my_requests.html', context)

def _has_date_in_range(dates, start, end):
    """True if any job date is within [start, end]. Undated (recurring/any-time) jobs always pass."""
    logger.debug("Any of %s between %s and %s", dates, start, end)
    if not dates or not start and not end:
        return True
    
    if start:
        start = datetime.datetime.strptime(start, "%Y-%m-%d")
    else:
        start = datetime.datetime.min

    if end:
        end = datetime.datetime.strptime(end, "%Y-%m-%d")
    else:
        end = datetime.datetime.max

    for date in dates:
        if start <= datetime.datetime.strptime(date.strip(), "%Y-%m-%d") <= end:
            return True

    return False

@login_required
def list_job_requests(request):
    """Find/List service requests."""

    # Flag/unflag, then redirect so a refresh doesn't resubmit.
    if request.method == 'POST':
        job_request = get_object_or_404(JobRequest, id=_to_int(request.POST.get('job_request_id')))
        flagged_request, created = FlaggedRequest.objects.get_or_create(interested_user=request.user, job_request=job_request)
        action = request.POST.get('action')
        if action == 'flag':
            flagged_request.is_interested = True
        elif action == 'unflag':
            flagged_request.is_interested = False
        flagged_request.save()
        return redirect(request.get_full_path())

    selections = __process_selection_fields(request)
    __check_services(request)

    logger.debug("Show all %s services within %s %s of me from %s to %s", selections['job_type_id'], selections['distance'],
                 selections['unit'], selections['start_date'], selections['end_date'])
    job_requests = []
    if selections['job_type_id']:
        job_requests = JobRequest.objects.filter(job_type__id=selections['job_type_id'])
        logger.debug("Results %s", job_requests.count())

    distance_filtered_job_requests = __filter_items_by_distance(job_requests, selections['location'], selections['distance'], selections['unit'])
    logger.debug("Results after distance filter %s", len(distance_filtered_job_requests))
    filtered_job_requests = []
    for job_request, distance in distance_filtered_job_requests:
        if _has_date_in_range(job_request.job_dates, selections['start_date'], selections['end_date']):
            filtered_job_requests.append([job_request, distance])

    logger.debug("Results after date filter %s", len(filtered_job_requests))

    flagged_requests = FlaggedRequest.objects.filter(interested_user=request.user, is_interested=True).values_list('job_request_id', flat=True)
    rejected_requests = FlaggedRequest.objects.filter(interested_user=request.user, is_interested=False).values_list('job_request_id', flat=True)

    context = selections.copy()
    context.update({
        'categories': get_all_job_categories_sorted(),
        'job_types': get_job_types_for_category_sorted(selections['category_id']) if selections['category_id'] else JobType.objects.none(),
        'use_distance': True,
        'job_requests': filtered_job_requests,
        'flagged_requests': flagged_requests,
        'rejected_requests': rejected_requests,
    })

    return render(request, 'services/list_requests.html', context)

# AJAX call to populate JobType dropdown
def get_job_types(request):
    category_id = _to_int(request.GET.get('category_id'))
    if category_id is None:
        return JsonResponse([], safe=False)
    job_types = get_job_types_for_category_id_sorted(category_id).values('id', 'name')
    return JsonResponse(list(job_types), safe=False)




@login_required
def create_job_request(request, job_type_id):
    """Create a new service request."""
    job_type = get_object_or_404(JobType, id=job_type_id, is_visible=True)

    if request.method == 'POST':
        form = JobRequestForm(request.POST, user=request.user)

        if form.is_valid():
            job_request = form.save(commit=False)
            job_request.job_type = job_type
            job_request.owner = request.user
            job_request.save()
            return redirect('services:list_my_requests')
    else:
        data={'address': request.user.address}
        form = JobRequestForm(initial=data, user=request.user)

    return render(request, 'services/edit_request.html', {'form': form, 'job_type': job_type, 'job_type_id': job_type_id, 'is_edit': False})

@login_required
def view_job_request(request, job_request_id):
    """View a new service request."""

    job_request = get_object_or_404(JobRequest, id=job_request_id)
    if job_request.job_dates:
        formatted_dates = [datetime.datetime.strptime(date, "%Y-%m-%d").strftime('%a, %b %d %Y') for date in job_request.job_dates]
    else:
        formatted_dates = None

    is_user_owner = request.user == job_request.owner
    reoccurring = RecurringOption(job_request.recurring or '').label
    unit = distance_unit(detect_country(request))
    if is_user_owner:
        interested_users = []
        request_flags = FlaggedRequest.objects.filter(job_request=job_request, is_interested=True)
        for flag in request_flags:
            interested_user = flag.interested_user
            distance = _distance(job_request.address, interested_user.address, unit)
            interested_users.append([interested_user, distance])
        context = {'job_request': job_request, 'owner_view':True, 'dates':formatted_dates, 'interested_users':interested_users, 'reoccurring':reoccurring, 'unit': unit}
    else:
        is_user_interested = FlaggedRequest.objects.filter(interested_user=request.user, job_request=job_request, is_interested=True).exists()
        job_distance = _distance(job_request.address, request.user.address, unit)
        context = {'job_request': job_request, 'owner_view':False, 'dates':formatted_dates, 'job_distance':job_distance, 'reoccurring':reoccurring, 'unit': unit, 'is_user_interested': is_user_interested,}

    return render(request, 'services/view_request.html', context)

@login_required
def edit_job_request(request, job_request_id):

    job_request = get_object_or_404(JobRequest, id=job_request_id)
    if request.user != job_request.owner:
        raise Http404()

    form = JobRequestForm(instance=job_request, user=request.user)

    if request.method == 'POST':
        form = JobRequestForm(request.POST, instance=job_request, user=request.user)
        if form.is_valid():            
            job_request = form.save(commit=False)
            job_request.save()
            return redirect('services:list_my_requests')


    return render(request, 'services/edit_request.html', {'form': form, 'job_request':job_request, 'job_type': job_request.job_type, 'job_request_id': job_request_id, 'is_edit': True})

@login_required
@require_POST
def delete_job_request(request, job_request_id):
    job_request = get_object_or_404(JobRequest, id=job_request_id)
    if request.user != job_request.owner:
        raise Http404()

    job_request.delete()
    messages.success(request, 'Job request deleted.')
    return redirect('services:list_my_requests')

@login_required
@require_POST
def toggle_interest(request, job_request_id):
    job_request = get_object_or_404(JobRequest, id=job_request_id)
    user = request.user

    # Check if the user has already expressed interest
    flagged_request, created = FlaggedRequest.objects.get_or_create(
        interested_user=user,
        job_request=job_request
    )

    # Toggle interest status
    flagged_request.is_interested = not flagged_request.is_interested
    flagged_request.save()

    return JsonResponse({'is_interested': flagged_request.is_interested})
