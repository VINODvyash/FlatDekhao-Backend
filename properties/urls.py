from django.urls import path

from .views import (
    create_property,
    delete_property,
    mark_property_sold,
    owner_dashboard,
    property_detail,
    property_list,
    update_property,
    upload_property_image,
)

urlpatterns = [
    path('', property_list),
    path('list/', property_list),  # kept as an alias so existing clients keep working
    path('<int:pk>/', property_detail),
    path('create/', create_property),
    path('upload-image/', upload_property_image),
    path('update/<int:pk>/', update_property),
    path('delete/<int:pk>/', delete_property),
    path('sold/<int:pk>/', mark_property_sold),
    path('dashboard/', owner_dashboard),
]
