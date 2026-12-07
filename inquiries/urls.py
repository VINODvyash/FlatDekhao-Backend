from django.urls import path

from .views import create_inquiry, get_inquiries, my_inquiries

urlpatterns = [

    path('', get_inquiries),
    path('create/', create_inquiry),
    path('my/', my_inquiries),
]
