from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from core.metrics import LOGIN_FAILURES, USER_REGISTRATIONS
from core.throttles import LoginThrottle, PasswordThrottle, RegisterThrottle

from .serializers import RegisterSerializer


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])  # FIX W10: stop mass sign-ups from one IP
def register_user(request):
    serializer = RegisterSerializer(data=request.data)

    if serializer.is_valid():
        user = serializer.save()
        USER_REGISTRATIONS.labels(role=user.role).inc()
        # FIX W4: a created resource should answer 201, not 200.
        return Response(
            {
                'message': 'User registered successfully',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'role': user.role,
                },
            },
            status=status.HTTP_201_CREATED,
        )

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginView(TokenObtainPairView):
    """JWT login with rate limiting.

    FIX W10: the stock TokenObtainPairView lets an attacker try unlimited
    passwords for a known username.
    """

    throttle_classes = [LoginThrottle]

    def finalize_response(self, request, response, *args, **kwargs):
        # DRF converts the authentication error into a 401 after post() returns,
        # so the failure is only visible here.
        if request.method == 'POST' and response.status_code == 401:
            LOGIN_FAILURES.inc()
        return super().finalize_response(request, response, *args, **kwargs)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_user(request):
    """FIX S1: JWTs cannot be "deleted", so logging out used to do nothing
    server-side. Blacklisting the refresh token makes logout real: it can no
    longer be exchanged for new access tokens."""
    refresh = request.data.get('refresh')
    if not refresh:
        return Response({'refresh': ['This field is required.']}, status=status.HTTP_400_BAD_REQUEST)

    try:
        token = RefreshToken(refresh)
        if str(token.get('user_id')) != str(request.user.pk):
            # a user may only revoke their own tokens
            return Response({'error': 'Invalid token.'}, status=status.HTTP_400_BAD_REQUEST)
        token.blacklist()
    except TokenError:
        return Response({'error': 'Invalid or expired token.'}, status=status.HTTP_400_BAD_REQUEST)

    return Response({'message': 'Logged out successfully'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([PasswordThrottle])
def change_password(request):
    """FIX S3: there was no way to change a password at all. After a change every
    outstanding refresh token is revoked, so a stolen session dies with the old
    password."""
    old_password = request.data.get('old_password')
    new_password = request.data.get('new_password')

    errors = {}
    if not old_password:
        errors['old_password'] = ['This field is required.']
    if not new_password:
        errors['new_password'] = ['This field is required.']
    if errors:
        return Response(errors, status=status.HTTP_400_BAD_REQUEST)

    user = request.user
    if not user.check_password(old_password):
        return Response({'old_password': ['Wrong password.']}, status=status.HTTP_400_BAD_REQUEST)

    if new_password == old_password:
        return Response(
            {'new_password': ['New password must be different from the old one.']},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        validate_password(new_password, user=user)
    except DjangoValidationError as exc:
        return Response({'new_password': list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

    user.set_password(new_password)
    user.save(update_fields=['password'])

    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)

    return Response({'message': 'Password changed. Please log in again.'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_profile(request):
    user = request.user

    return Response({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'role': user.role,
        'phone': user.phone,
    })
