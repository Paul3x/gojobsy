from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.urls import reverse

from .forms import AddressForm
from .utils import detect_country

CHECKED_ADDRESS_KEY = 'checked_address'  # session: last checked address + coordinates


def _locate(request, address):
    """Set coordinates server-side: reuse the last check if the address is unchanged, else look it up."""
    text = str(address)
    checked = request.session.get(CHECKED_ADDRESS_KEY) or {}
    if checked.get('text') == text and checked.get('lat') is not None:
        address.latitude, address.longitude = checked['lat'], checked['lon']
    else:
        address.locate()
        request.session[CHECKED_ADDRESS_KEY] = {'text': text, 'lat': address.latitude, 'lon': address.longitude}
    return address.is_address_located()


@login_required
def add_address(request):
    """Check an address on the map, and add it to the user's address book."""
    if request.method != 'POST':
        form = AddressForm(initial={'country': detect_country(request)})
        return render(request, 'locations/address.html', {'form': form, 'is_checked': False, 'map_url': ''})

    user = request.user
    form = AddressForm(request.POST)
    map_url = ''
    if form.is_valid():
        new_address = form.save(commit=False)

        # Reuse an identical address already in the book (keeping the new name).
        for address in user.address_book.all():
            if str(address) == str(new_address):
                address.name = new_address.name
                new_address = address
                break

        if not new_address.is_address_located() and not _locate(request, new_address):
            messages.warning(request, "We couldn't find that address on the map. Please check it, or try again later.")

        if 'saveAddress' in request.POST:
            new_address.save()
            user.address_book.add(new_address)
            if not user.address:
                user.address = new_address
                user.save()
            messages.success(request, 'Address saved.')
            return redirect(reverse('accounts:edit_profile') + '#address')

        map_url = new_address.get_map_url()

    return render(request, 'locations/address.html', {'form': form, 'is_checked': True, 'map_url': map_url})
