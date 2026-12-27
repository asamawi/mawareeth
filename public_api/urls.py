from django.urls import path

from public_api import mcp, views

app_name = 'public_api'

urlpatterns = [
    path('calculate/', views.CalculateView.as_view(), name='calculate'),
    path('relationships/', views.RelationshipsView.as_view(), name='relationships'),
    path('bases/', views.BasesView.as_view(), name='bases'),
    path('openapi.json', views.OpenAPIView.as_view(), name='openapi'),
    path('mcp/', mcp.MCPView.as_view(), name='mcp'),
]
