import ipaddress
import logging

import geopy.distance
import requests
from django.conf import settings
from django.core.cache import cache
from django_countries import countries
from geopy.exc import GeopyError
from geopy.geocoders import Nominatim

logger = logging.getLogger(__name__)

DEFAULT_COUNTRY = 'US'                       # used when a country can't be detected
MILES_COUNTRIES = {'US', 'GB', 'LR', 'MM'}   # everyone else uses km
POSTAL_CACHE_SECONDS = 60 * 60 * 24 * 30
IP_CACHE_SECONDS = 60 * 60 * 24


def valid_country(code):
    """Upper-case 2-letter code if it is a real country, else None."""
    code = str(code or '').strip().upper()
    return code if code in dict(countries) else None


def distance_unit(country_code):
    """'miles' or 'km', the units used in that country."""
    return 'miles' if (valid_country(country_code) or DEFAULT_COUNTRY) in MILES_COUNTRIES else 'km'


def distance_between(point_a, point_b, unit):
    """Distance between two (lat, lon) points in 'miles' or 'km'."""
    distance = geopy.distance.distance(point_a, point_b)
    return distance.miles if unit == 'miles' else distance.km


def get_zip_to_lat_lon(zip_code, country_code=DEFAULT_COUNTRY):
    """(lat, lon) for a postal code in a country, or None. Successful lookups are cached."""
    zip_code = (zip_code or '').strip()
    if not zip_code:
        return None
    country_code = valid_country(country_code) or DEFAULT_COUNTRY
    key = f"postal_lat_lon:{country_code}:{zip_code.replace(' ', '').upper()}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    try:
        geolocator = Nominatim(user_agent='GoJobsy/1.0', timeout=5)
        location = geolocator.geocode({'postalcode': zip_code}, country_codes=country_code.lower())
        if not location:  # e.g. PO-box-only codes such as 30301 are only found by a free-text search
            location = geolocator.geocode(f'{zip_code}, {dict(countries)[country_code]}',
                                          country_codes=country_code.lower())
    except GeopyError as e:
        logger.warning('Postal code lookup failed for %s %s: %s', country_code, zip_code, e)
        return None
    if not location:
        return None
    result = (location.latitude, location.longitude)
    cache.set(key, result, POSTAL_CACHE_SECONDS)
    return result


def get_location_from_ip(ip_address):
    """(lat, lon, postal, country) guessed from the visitor's IP via ipinfo.io; all None if unknown."""
    unknown = (None, None, None, None)
    try:
        ip = ipaddress.ip_address((ip_address or '').strip())
        if ip.is_private or ip.is_loopback:
            if not settings.DEBUG:
                return unknown  # production: don't use the server's own IP
            url, key = 'https://ipinfo.io/json', 'ip_location:self'  # local dev: this machine's IP
        else:
            url, key = f'https://ipinfo.io/{ip}/json', f'ip_location:{ip}'
        cached = cache.get(key)
        if cached is not None:
            return cached
        response = requests.get(url, timeout=3)
        response.raise_for_status()
        data = response.json()
        lat, lon = map(float, data['loc'].split(','))
        result = (lat, lon, data.get('postal'), valid_country(data.get('country')))
        cache.set(key, result, IP_CACHE_SECONDS)
        return result
    except (ValueError, KeyError, requests.RequestException) as e:
        logger.warning('IP location lookup failed for %s: %s', ip_address, e)
        return unknown


def get_client_ip(request):
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]  # Take the first IP in the list
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip


def guess_zip_lat_lon(request):
    """(location, postal, country) from the visitor's IP; location is None if unknown."""
    lat, lon, zip_code, country = get_location_from_ip(get_client_ip(request))
    return ((lat, lon) if lat is not None else None), zip_code, country


def detect_country(request):
    """The visitor's country: their primary address, then an IP guess, then the default (US)."""
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated and user.address and user.address.country:
        return user.address.country.code
    return guess_zip_lat_lon(request)[2] or DEFAULT_COUNTRY
