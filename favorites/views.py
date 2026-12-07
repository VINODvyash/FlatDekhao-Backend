from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.pagination import paginated_response
from properties.models import Property

from .models import Favorite
from .serializers import FavoriteSerializer


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_favorite(request, property_id):
    # FIX W3: Property.objects.get() was not guarded, so an unknown id crashed
    # with HTTP 500 instead of returning 404.
    try:
        property_obj = Property.objects.get(id=property_id)
    except Property.DoesNotExist:
        return Response({'error': 'Property not found'}, status=status.HTTP_404_NOT_FOUND)

    _, created = Favorite.objects.get_or_create(user=request.user, property=property_obj)

    if created:
        return Response({'message': 'Added to favorites'}, status=status.HTTP_201_CREATED)

    # FIX W14: the "already exists" branch used to say "Addes to favorites".
    return Response({'message': 'Already in favorites'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_favorites(request):
    favorites = (
        Favorite.objects
        .filter(user=request.user)
        .select_related('property')
        .order_by('-created_at')
    )
    return paginated_response(favorites, request, FavoriteSerializer)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_favorite(request, property_id):
    deleted, _ = Favorite.objects.filter(user=request.user, property_id=property_id).delete()

    if not deleted:
        return Response({'error': 'Not in favorites'}, status=status.HTTP_404_NOT_FOUND)

    return Response({'message': 'Removed from favorites'})
