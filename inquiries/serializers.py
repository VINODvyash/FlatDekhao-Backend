from rest_framework import serializers

from .models import Inquiry


class InquirySerializer(serializers.ModelSerializer):
    property_title = serializers.CharField(source='property.title', read_only=True)

    customer_phone = serializers.RegexField(
        r'^[+\d][\d\s\-]{6,18}$',
        max_length=20,
        error_messages={'invalid': 'Enter a valid phone number.'},
    )

    class Meta:
        model = Inquiry
        fields = '__all__'
        read_only_fields = ['created_at']
        # FIX W12: unbounded message text on a public, unauthenticated endpoint.
        extra_kwargs = {'message': {'max_length': 2000}}

    def validate_property(self, value):
        # FIX W12: people could send inquiries about properties already sold.
        if value.status != 'available':
            raise serializers.ValidationError('This property is no longer available.')
        return value
