from django.urls import path
from .views import *
from .views import owner_dashboard

from .views import (
    property_list,
    mark_property_sold,
)

urlpatterns = [
    path('create/', create_property),
    path('upload-image/', upload_property_image),
    path('<int:pk>/', property_detail),
    path('', property_list),
    path('update/<int:pk>/', update_property),
    path('delete/<int:pk>/', delete_property),
    path('list/', property_list),
    path('sold/<int:pk>/', mark_property_sold),
    path('dashboard/',owner_dashboard),

]