from django.urls import path
from .views import (
    
    add_favorite,
    my_favorites,
    remove_favorite
)

urlpatterns = [
    path('add/<int:property_id>/', add_favorite),
    path('', my_favorites),
    path('remove/<int:property_id>/', remove_favorite),
]