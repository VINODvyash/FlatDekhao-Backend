from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import LoginView, change_password, logout_user, register_user, user_profile

urlpatterns = [
    path('register/', register_user),
    path('login/', LoginView.as_view()),
    path('logout/', logout_user),
    path('change-password/', change_password),
    path('token/refresh/', TokenRefreshView.as_view()),
    path('profile/', user_profile),
]
