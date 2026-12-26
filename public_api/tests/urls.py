"""The URLconf of these tests: the public routes alone, whatever the environment's PUBLIC_API_ENABLED says."""
from django.urls import include, path

urlpatterns = [path('api/public/v1/', include('public_api.urls'))]
