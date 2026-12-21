from django.urls import path, include

from django.conf import settings
from django.conf.urls.static import static

from . import views

app_name = 'services'
urlpatterns = [
    path('myrequests/', views.list_my_requests, name='list_my_requests'),
    path('requests/', views.list_job_requests, name='list_job_requests'),
    path('providers/', views.list_service_providers, name='list_service_providers'),
    path('providers/job_id/<int:job_type_id>/', views.list_service_providers, name='list_service_providers_preselected'),
    path('get-job-types/', views.get_job_types, name='get_job_types'),
    path('create_request/<int:job_type_id>/', views.create_job_request, name='create_job_request'),
    path('view_request/<int:job_request_id>/', views.view_job_request, name='view_job_request'),
    path('edit_request/<int:job_request_id>/', views.edit_job_request, name='edit_job_request'),
    path('delete_request/<int:job_request_id>/', views.delete_job_request, name='delete_job_request'),
    path('toggle-interest/<int:job_request_id>/', views.toggle_interest, name='toggle_interest'),
]