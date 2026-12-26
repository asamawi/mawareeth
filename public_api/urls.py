from django.urls import path

from public_api import views

app_name = 'public_api'

urlpatterns = [
    path('calculate/', views.CalculateView.as_view(), name='calculate'),
]
