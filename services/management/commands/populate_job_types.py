from django.core.management.base import BaseCommand
from services.models import JobCategory, JobType  
from services.data import job_types_data

class Command(BaseCommand):
    help = 'Populate JobCategory and JobType with initial data'

    def handle(self, *args, **kwargs):
        # Create or update JobCategories
        for category_name, category_data in job_types_data.items():
            category, created = JobCategory.objects.update_or_create(
                name=category_name,
                defaults={'description': category_data['description']}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created JobCategory: {category.name}'))
            else:
                self.stdout.write(self.style.WARNING(f'Updated JobCategory: {category.name}'))

            # Create or update JobTypes
            existing_job_types = set(JobType.objects.filter(category=category).values_list('name', flat=True))
            provided_job_types = set(category_data['job_types'].keys())

            for job_type_name, job_type_desc in category_data['job_types'].items():
                job_type, created = JobType.objects.update_or_create(
                    name=job_type_name,
                    category=category,
                    defaults={'description': job_type_desc}
                )
                if created:
                    self.stdout.write(self.style.SUCCESS(f'Created JobType: {job_type.name}'))
                else:
                    self.stdout.write(self.style.WARNING(f'Updated JobType: {job_type.name}'))

            # Handle "deactivation" of JobTypes not in provided data
            for job_type in existing_job_types - provided_job_types:
                JobType.objects.filter(name=job_type, category=category).update(is_visible=False)
                self.stdout.write(self.style.SUCCESS(f'Set JobType: {job_type} in category {category.name} to not visible'))

        # Handle "deactivation" of JobCategories not in provided data
        existing_categories = set(JobCategory.objects.values_list('name', flat=True))
        provided_categories = set(job_types_data.keys())

        for category in existing_categories - provided_categories:
            JobCategory.objects.filter(name=category).update(is_visible=False)
            self.stdout.write(self.style.SUCCESS(f'Set JobCategory: {category} to not visible'))

        self.stdout.write(self.style.SUCCESS('Database populated or updated successfully!'))
