from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Favorite
from .serializers import FavoriteSerializer
from properties.models import Property


#Add to Favorites
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_favorite(request, property_id):

    property_obj = Property.objects.get(id=property_id)

    fovorite, created = Favorite.objects.get_or_create(
        user=request.user,
        property=property_obj
    )

    if not created:
        return Response({
            "message": "Addes to favorites"
        })

    return Response({
        "message": "Added to favorites"
    })



#My Favorite 
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_favorites(request):
    
    favorites = Favorite.objects.filter(
        user=request.user
    )

    serializer = FavoriteSerializer(
        favorites,
        many=True
    )

    return Response(serializer.data)
    

#Remove Favorite
@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_favorite(request, property_id):

    Favorite.objects.filter(
        user=request.user,
        property_id=property_id
            ).delete()
    
    return Response({
        "message": "Removed from favorites"
    })








# Create your views here.
