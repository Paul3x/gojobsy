# views.py

# Django built-in imports
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.core.mail import EmailMultiAlternatives
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.html import strip_tags
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

# Email validation libraries
from django.contrib.auth.tokens import default_token_generator

# Local application imports
from .forms import CustomUserCreationForm, ProfileForm, RatingForm, count_signup
from .models import AppUser, Rating, RatingHelpful
from .utils import get_reviews, rating_to_stars 
from gojobsy.utils import enable_back_button
from chat.notifications import user_from_unsubscribe_token
from services.forms import ProviderInfoForm
from services.models import JobType, ProviderInfo
from services.utils import get_all_grouped_job_types, get_filtered_grouped_job_types

import json
import logging
import smtplib

logger = logging.getLogger(__name__)

# Create your views here.
def profile(request, profile_name):
    """Show all user information"""
    view_user = get_object_or_404(AppUser, username = profile_name)   
    service_data = get_filtered_grouped_job_types(view_user)
    highlighted_reviews, unhighlighted_reviews = get_reviews(view_user)
    average_rating = view_user.average_rating()
    stars = rating_to_stars(average_rating)

    context = {
        'view_user': view_user, 
        'request' : request,
        'services' : service_data,
        'average_rating': average_rating,
        'stars': stars,
        'highlighted_reviews': highlighted_reviews,
        'unhighlighted_reviews': unhighlighted_reviews,
        'enable_back_button': enable_back_button(request),
    }

    return render(request, 'profile/profile.html', context)

@login_required
def new_profile(request):
    """Profiles are created and edited on the edit profile page."""
    return redirect('accounts:edit_profile')

@login_required
def edit_profile(request):
    """Add or edit profile."""

    email = request.user.email

    provider_info, is_new = ProviderInfo.objects.get_or_create(owner=request.user)
    # get_or_create does not always create so check for that
    if not provider_info:
        provider_info = ProviderInfo()
    if is_new: 
        request.user.providerinfo=provider_info
        expanded_categories = None
    else:
        expanded_categories = list({job.category for job in provider_info.job_types.all()})


    selected_jobs = provider_info.job_types.all()
    active_tab = None

    if request.method != 'POST':
        #Initial request; prefill form with current entry.
        p_form = ProfileForm(instance=request.user)
        pi_form = ProviderInfoForm(instance=provider_info)
    else:
        # Validate a copy so a rejected form doesn't leave unsaved values on request.user.
        p_form = ProfileForm(instance=AppUser.objects.get(pk=request.user.pk), data=request.POST, files=request.FILES)
        pi_form = ProviderInfoForm(request.POST, instance=provider_info)

        # All tabs submit together: save all or nothing.
        if p_form.is_valid() and pi_form.is_valid():
            if p_form.cleaned_data['email'] != email:
                p_form.instance.email_verified = False
            p_form.save()
            pi_form.save()
            return redirect('accounts:profile', profile_name=p_form.instance.username)

        messages.error(request, 'Nothing was saved. Please fix the highlighted fields.')
        # Reopen the tab with the first error and keep the ticked services.
        if p_form.errors:
            active_tab = 'about'
        elif 'job_types' in pi_form.errors:
            active_tab = 'services'
        else:
            active_tab = 'transportation'
        selected_jobs = JobType.objects.filter(id__in=[i for i in request.POST.getlist('job_types') if i.isdigit()])

    user = request.user
    all_services = get_all_grouped_job_types()

    # Display a blank or invalid form
    context = {
        'p_form':p_form,
        'user':user,
        'pi_form':pi_form,
        'provider_info': provider_info,
        'services' : all_services,
        'expanded_categories': expanded_categories,
        'selected_jobs': selected_jobs,
        'active_tab': active_tab,
    }
    return render(request, 'profile/edit_profile.html', context)


@login_required
def address_book(request):
    """The address book lives on a tab of the edit profile page."""
    return redirect(reverse('accounts:edit_profile') + '#address')

def _render_address_book_tile(user):
    return render_to_string('profile/includes/address_book_tile.html', {
        'address_book': user.address_book.all(),
        'user': user,
    })

@login_required
@require_POST
def set_primary_address(request, address_id):
    """Set one of the user's own addresses as their primary address."""
    address = get_object_or_404(request.user.address_book, id=address_id)

    request.user.address = address
    request.user.save()

    return JsonResponse({'success': True, 'html': _render_address_book_tile(request.user)})

@login_required
@require_POST
def delete_address(request, address_id):
    """Delete one of the user's own addresses from their address book."""
    user = request.user
    address = get_object_or_404(user.address_book, id=address_id)

    can_delete = not address.service_requests.exists()
    message = 'You cannot delete this address because it is associated with one or more of your job postings.'
    if can_delete:
        user.address_book.remove(address)
        address.delete()
        message = None

    address_book_html = _render_address_book_tile(user)

    return JsonResponse({
        'success': can_delete, 
        'html': address_book_html, 
        'message': message
    })

def __send_verification_email(request, user):
    """Send the verification email. Returns False (and logs) on failure."""
    token = default_token_generator.make_token(user)
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    verification_link = request.build_absolute_uri(
        reverse('accounts:verify_email', kwargs={'uidb64': uid, 'token': token})
    )

    # Prepare and send email
    subject = 'Please verify your email'
    html_message = render_to_string('registration/verify_email.html', {
        'verification_link': verification_link,
        'user': user
    })
    plain_message = strip_tags(html_message)  # Convert HTML to plain text

    email = EmailMultiAlternatives(
        subject,
        plain_message,
        None,  # From: DEFAULT_FROM_EMAIL
        [user.email],  # To email
    )
    email.attach_alternative(html_message, "text/html")  # Attach HTML version
    try:
        email.send()
    except (smtplib.SMTPException, OSError):
        logger.exception('Could not send verification email to user id=%s', user.pk)
        return False
    return True

def register(request):
    """Register a new user."""
    if request.method != 'POST':
        form = CustomUserCreationForm()
    else:
        form = CustomUserCreationForm(data=request.POST, request=request)
        if form.is_valid():
            new_user = form.save(commit=False)
            new_user.email_verified = False
            new_user.save()
            count_signup(request)

            # Log the user in
            user = authenticate(username=new_user.username, password=form.cleaned_data['password1'])
            if user is not None:
                login(request, user)

            if not __send_verification_email(request, new_user):
                messages.warning(request, "Your account was created, but we couldn't send the verification email. "
                                          "You can resend it from your profile later.")

            return redirect('accounts:profile', profile_name=new_user.username)

    context = {'form': form}
    return render(request, 'registration/register.html', context)

def verify_email(request, uidb64, token):
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = AppUser.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, AppUser.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        user.email_verified = True
        user.save()
        messages.success(request, 'Email successfully verified.')
        if request.user.is_authenticated:
            return redirect('accounts:profile', profile_name=request.user.username)
        else:
            return redirect('accounts:login')  # Redirect to login after verification
    else:
        if request.user.is_authenticated:
            messages.error(request, 'Email verification failed!')
            return redirect('accounts:profile', profile_name=request.user.username)
        else:
            return redirect('accounts:login')
    
@login_required
def send_verification_email(request):
    user = request.user
    now = timezone.now()

    # Check if 3 minutes have passed since the last email
    if user.last_verification_email_sent is None or (now - user.last_verification_email_sent).total_seconds() >= 180:
        if __send_verification_email(request, user):
            user.last_verification_email_sent = now
            user.save()
            messages.success(request, 'Verification email sent!<br>Please check your email.')
        else:
            messages.error(request, "Sorry, we couldn't send the verification email. Please try again later.")
    else:
        messages.error(request, 'You must wait before sending another verification email.<br>Please check your email for the verfication link.')

    return redirect('accounts:profile', profile_name=user.username)

def user_reviews(request, profile_name):
    """Reviews live on a tab of the user's profile page."""
    get_object_or_404(AppUser, username=profile_name)
    return redirect(reverse('accounts:profile', kwargs={'profile_name': profile_name}) + '#reviews')


@login_required
def edit_review(request, profile_name):
    rated_user = get_object_or_404(AppUser, username=profile_name)
    if rated_user == request.user:
        messages.error(request, "You can't review yourself.")
        return redirect('accounts:profile', profile_name=profile_name)

    # Attempt to retrieve an existing review for the rated user
    review = Rating.objects.filter(rated_user=rated_user, user=request.user).first()
    if request.method == 'POST':
        form = RatingForm(request.POST, instance=review)  # Pass the existing review if it exists
        if form.is_valid():
            rating = form.save(commit=False)
            rating.user = request.user
            rating.rated_user = rated_user
            rating.save()
            messages.success(request, 'Your review has been submitted or updated!')
            return redirect('accounts:profile', profile_name=profile_name)
    else:
        form = RatingForm(instance=review)  # Load existing review or a blank form

    context = {
        'form': form,
        'rated_user': rated_user,
        'review': review,  # Include the review object for context
    }
    return render(request, 'reviews/edit_review.html', context)

@login_required
@require_POST
def vote_helpful(request, review_id):
    """Toggle a helpful/unhelpful vote; voting the same way twice removes it."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    if not isinstance(data, dict) or 'is_helpful' not in data:
        return JsonResponse({'error': 'is_helpful is required'}, status=400)

    # Accept a real boolean or the strings 'true' / 'false'
    raw = data['is_helpful']
    is_helpful = raw if isinstance(raw, bool) else str(raw).strip().lower() == 'true'

    rating = get_object_or_404(Rating, id=review_id)
    vote, _ = RatingHelpful.objects.get_or_create(rating=rating, user=request.user)
    vote.is_helpful = None if vote.is_helpful == is_helpful else is_helpful
    vote.save()

    up_votes, down_votes = rating.count_votes()
    return JsonResponse({
        'success': True,
        'helpful_count': up_votes,
        'unhelpful_count': down_votes,
    })


@csrf_exempt  # the signed link is the authorization; mail apps' one-click unsubscribe posts without a CSRF token
def unsubscribe(request, token):
    """Turn off unread-message emails from the link in one. GET asks first, so link scanners don't unsubscribe."""
    user = user_from_unsubscribe_token(token)
    if user is None:
        raise Http404('Invalid unsubscribe link.')
    if request.method == 'POST':
        AppUser.objects.filter(pk=user.pk).update(receive_notifications=False)
    return render(request, 'registration/unsubscribe.html', {'done': request.method == 'POST'})
