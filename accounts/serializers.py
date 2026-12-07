from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})

    # FIX W4: email was optional in the serializer but required by the view
    # code (validated_data['email']) -> KeyError -> HTTP 500.
    email = serializers.EmailField(required=True)

    # FIX W4: 'role' was freely writable, so anyone could register as 'admin'.
    # Self-registration is limited to owner / tenant.
    role = serializers.ChoiceField(
        choices=[('owner', 'Owner'), ('tenant', 'Tenant')],
        default='tenant',
    )

    phone = serializers.RegexField(
        r'^\+?\d{7,14}$',
        required=False,
        allow_blank=True,
        allow_null=True,
        error_messages={'invalid': 'Enter 7-14 digits, optionally starting with +.'},
    )

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'password', 'phone', 'role']

    def validate_email(self, value):
        # FIX W4: duplicate emails were allowed.
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return value

    def validate(self, attrs):
        # FIX W4: Django's password validators were configured but never run,
        # so a password like "1" was accepted.
        candidate = User(username=attrs.get('username', ''), email=attrs.get('email', ''))
        try:
            validate_password(attrs['password'], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)}) from exc
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            phone=validated_data.get('phone') or None,
            role=validated_data.get('role', 'tenant'),
        )
