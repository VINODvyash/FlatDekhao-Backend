from rest_framework import serializers

from .models import Favorite


class FavoriteSerializer(serializers.ModelSerializer):
    property_title = serializers.CharField(source='property.title', read_only=True)

    class Meta:
        model = Favorite
        fields = '__all__'
        read_only_fields = ['user', 'property', 'created_at']
