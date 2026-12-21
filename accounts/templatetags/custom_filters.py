from django import template
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from accounts.utils import rating_to_stars

register = template.Library()

# All helpers build HTML with format_html, which escapes user-controlled values
# (names, URLs). Their output is already marked safe, so `|safe` in templates is harmless.
#
# example:
# {% load custom_filters %}
# {{ request.user|get_name_tag_small }}
# {% get_name_tag_link_small user as name_tag %}{{ name_tag }}

STAR_COLORS = {2: '#fbc02d', 1: '#ffeb3b', 0: '#ccc'}  # filled, half, empty


def _short_name(user):
    """'First L.' — or just 'First' when there is no last name."""
    if user.last_name:
        return f'{user.first_name} {user.last_name[0]}.'
    return user.first_name or user.username


def _generate_image_tag(user, width, height):
    """Helper function to create an image tag with specified width and height."""
    if user and user.profile_image:
        return format_html(
            '<img width="{}" height="{}" src="{}" style="border-radius: 50%">',
            width, height, user.profile_image.url,
        )
    return ''


def _profile_url(context, user):
    request = context.get('request')
    url = reverse('accounts:profile', kwargs={'profile_name': user.username})
    return f'{url}?from={request.path}' if request else url


@register.filter(name='short_name')
def short_name(user):
    """'First L.' for compact lists."""
    return _short_name(user) if user else ''


@register.filter(name='get_pic_tag_tiny')
def get_pic_tag_tiny(user):
    return _generate_image_tag(user, width=15, height=15)


@register.filter(name='get_pic_tag_small')
def get_pic_tag_small(user):
    return _generate_image_tag(user, width=30, height=30)


@register.filter(name='get_name_tag_small')
def get_name_tag_small(user):
    if not user:
        return ''
    return format_html('{} {}', _generate_image_tag(user, width=50, height=50), _short_name(user))


@register.simple_tag(takes_context=True)
def get_name_tag_link_small(context, user):
    if not user:
        return ''
    return format_html(
        '<a class="nav-link" style="display: inline-block; padding: 5px; margin: 5px;" href="{}">{} {}</a>',
        _profile_url(context, user), _generate_image_tag(user, width=50, height=50), _short_name(user),
    )


@register.simple_tag(takes_context=True)
def get_rated_name_tag_link_small(context, user):
    if not user:
        return ''
    average_rating = user.average_rating()
    stars = format_html_join(
        '', '<span style="font-size: 1em; color: {};">&#9733;</span>',
        ((STAR_COLORS[star],) for star in rating_to_stars(average_rating)),
    )
    image_url = user.profile_image.url if user.profile_image else ''
    return format_html(
        '<a href="{}" style="display: inline-flex; align-items: center; text-decoration: none; color: inherit; '
        'padding: 5px; border: 0px solid #ddd; border-radius: 8px; margin: 5px;">'
        '<img src="{}" alt="{}" style="border-radius: 50%; width: 50px; height: 50px;"/>'
        '<div style="display: flex; flex-direction: column; margin-left: 10px;">'
        '<span style="font-weight: bold; font-size: 1em; white-space: nowrap; overflow: hidden; '
        'text-overflow: ellipsis;">{}</span>'
        '<div style="display: flex; align-items: center;">{}'
        '<span style="margin-left: 5px; font-size: 0.9em; color: #666;">{}</span>'
        '</div></div></a>',
        _profile_url(context, user), image_url, user.first_name, _short_name(user), stars, average_rating,
    )
