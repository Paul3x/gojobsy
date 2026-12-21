from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
import logging
import os
import random

import requests
from django.conf import settings
from django_countries.fields import CountryField

logger = logging.getLogger(__name__)

# Create your models here.

class Address(models.Model):
    """Represents an address"""
    name = models.CharField(max_length=100)
    street_address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20)
    country = CountryField(default='US')
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    
    def __str__(self):
        return self._get_full_address_()
    
    def _get_full_address_(self):
        parts = [self.street_address, self.city, self.state, self.postal_code, self.country.name]
        return ', '.join(part for part in parts if part)
    
    def is_address_located(self):
        return (self.latitude is not None) and (self.longitude is not None)

    def get_map_url(self, force=False):
        """OpenStreetMap embed URL for this address, or "" if it has no coordinates."""
        if not self.is_address_located() and force:
            self.locate()
        if not self.is_address_located():
            return ""
        points= [round(self.longitude-0.001, 5),
                 round(self.latitude-0.001, 5),
                 round(self.longitude+0.001, 5),
                 round(self.latitude+0.001, 5)]
        # refresh error work around
        points[0] = random.uniform(points[0]-0.000_005, points[0]+0.000_005)
        map_url = f'https://www.openstreetmap.org/export/embed.html?bbox={points[0]},{points[1]},{points[2]},{points[3]}&layer=mapnik'
        return map_url

    def locate(self):
        """Look up latitude/longitude with the OpenCage Geocoding API. Returns (lat, lon), or (None, None)."""
        self.latitude, self.longitude = None, None
        api_key = getattr(settings, 'OPENCAGE_API_KEY', None) or os.environ.get('OPENCAGE_API_KEY')
        if not api_key:
            logger.error('Address lookup skipped: OPENCAGE_API_KEY is not set')
            return self.get_lat_lon()

        try:
            response = requests.get(
                'https://api.opencagedata.com/geocode/v1/json',
                params={'q': self._get_full_address_(), 'key': api_key, 'limit': 1, 'no_annotations': 1,
                        'countrycode': self.country.code.lower()},
                timeout=10,
            )
            data = response.json()
        except (requests.RequestException, ValueError) as e:
            logger.error('Address lookup failed to reach OpenCage: %s', type(e).__name__)
            return self.get_lat_lon()

        if response.status_code != 200:
            # e.g. 401 unknown/disabled key, 402 quota exceeded, 429 rate limited
            logger.error('Address lookup rejected by OpenCage: HTTP %s %s',
                         response.status_code, data.get('status', {}).get('message', ''))
            return self.get_lat_lon()

        if data.get('results'):
            location = data['results'][0]['geometry']
            self.latitude, self.longitude = location['lat'], location['lng']
        return self.get_lat_lon()

    def get_lat_lon(self):
        return self.latitude, self.longitude