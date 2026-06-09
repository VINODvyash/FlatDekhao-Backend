from django.urls import path
from .views import *


urlpatterns = [

    path('', get_inquiries),
    path('create/', create_inquiry),
    path('my/', my_inquiries),
]