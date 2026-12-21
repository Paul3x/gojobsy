from .models import JobType, JobCategory

from django.db.models import Case, When, IntegerField
from collections import defaultdict

def get_all_job_types_sorted():
    job_types = JobType.objects.filter(is_visible=True).annotate(
        sort_order=Case(
            When(name='Other', then=1),  # Lowest priority (last)
            default=0,  # Default sort order for other categories
            output_field=IntegerField(),
        )
    ).order_by('sort_order', 'name')

    return job_types

def get_job_types_for_category_sorted(job_category):
    job_types = JobType.objects.filter(is_visible=True, category=job_category).annotate(
        sort_order=Case(
            When(name='Other', then=1),  # Lowest priority (last)
            default=0,  # Default sort order for other categories
            output_field=IntegerField(),
        )
    ).order_by('sort_order', 'name')

    return job_types

def get_job_types_for_category_id_sorted(job_category_id):
    job_types = JobType.objects.filter(is_visible=True, category_id=job_category_id).annotate(
        sort_order=Case(
            When(name='Other', then=1),  # Lowest priority (last)
            default=0,  # Default sort order for other categories
            output_field=IntegerField(),
        )
    ).order_by('sort_order', 'name')
    return job_types

def get_all_job_categories_sorted():
    categories = JobCategory.objects.filter(is_visible=True).annotate(
        sort_order=Case(
            When(name='Helper/Job Assistant', then=-1),  # Highest priority (first)
            When(name='Miscellaneous Services', then=1),  # Lowest priority (last)
            default=0,  # Default sort order for other categories
            output_field=IntegerField(),
        )
    ).order_by('sort_order', 'name')

    return categories

def get_services_provided_by_user(user):
    service_data = []
    if hasattr(user, 'providerinfo') and user.providerinfo is not None:
        services = list(user.providerinfo.job_types.values_list('category__name', 'name'))
        #services = [('Helper/Job Assistant', 'Construction'), ('Helper/Job Assistant', 'Lawncare'), ('Helper/Job Assistant', 'Cleaning'), ('Helper/Job Assistant', 'Events'), ('Cleaning Services', 'House Cleaner'), ('Cleaning Services', 'Commercial Cleaner')]

        # Use defaultdict to automatically create lists for each new category
        grouped_services = defaultdict(list)

        # Organize services by category
        for category, job_name in services:
            grouped_services[category].append(job_name)

        # Build the service_data list in one step
        service_data = [{'category': category, 'job_types': job_names} for category, job_names in grouped_services.items()]

    return service_data

def get_all_grouped_job_types():
    """ Returns Queryset """
    categories = get_all_job_categories_sorted()

    return [{'category': category, 'job_types': get_job_types_for_category_sorted(category)} for category in categories]

def get_filtered_grouped_job_types(user):
    """ Returns Queryset """
    if not hasattr(user, 'providerinfo'):
        return []
    categories = get_all_job_categories_sorted()
    user_job_types = user.providerinfo.job_types.all()

    return [
        {
            'category': category,
            'job_types': [
                job_type for job_type in get_job_types_for_category_sorted(category) if job_type in user_job_types
            ]
        }
        for category in categories
        if any(job_type in user_job_types for job_type in get_job_types_for_category_sorted(category))
    ]
