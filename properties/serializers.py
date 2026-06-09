from rest_framework import serializers
from .models import Property, PropertyImage

class PropertyImageSerializer(serializers.ModelSerializer):
   

    class Meta:
        model = PropertyImage
        fields = ['id', 'property','image']
        

class PropertyImageSerializer(serializers.ModelSerializer):

    owner_name = serializers.CharField(source='property.owner.username', read_only=True)

    images = PropertyImageSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = PropertyImage
        fields = '__all__'
        read_only_fields = ['owner']

class PropertyImageSerializer(serializers.ModelSerializer):

    class Meta:
        model = PropertyImage
        fields = ['id', 'image']

class PropertySerializer(serializers.ModelSerializer):



    images = PropertyImageSerializer(many=True, read_only=True)

    
    class Meta:
        model = Property
        fields = '__all__'
        read_only_fields = ['owner']