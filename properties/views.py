from decimal import Decimal, InvalidOperation

from django.db.models import Count, Q
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.metrics import IMAGE_UPLOADS, PROPERTIES_CREATED, PROPERTIES_SOLD
from core.pagination import paginated_response
from core.throttles import UploadThrottle
from inquiries.models import Inquiry

from .models import Property
from .serializers import PropertyImageUploadSerializer, PropertySerializer

MAX_IMAGES_PER_PROPERTY = 10

SORT_OPTIONS = {
    'price_low': 'price',
    'price_high': '-price',
    'newest': '-created_at',
    'oldest': 'created_at',
}


# ---------------------------------------------------------------- helpers

def _not_found():
    return Response({'error': 'Property not found'}, status=status.HTTP_404_NOT_FOUND)


def _get_property(pk):
    """Return (property, None) or (None, 404 response).

    FIX W3: every view used `except Property.DoesNotExists` (note the extra 's').
    That attribute does not exist, so a missing id raised AttributeError and the
    API answered 500 instead of 404.
    """
    try:
        return Property.objects.get(pk=pk), None
    except Property.DoesNotExist:
        return None, _not_found()


def _can_list_properties(user):
    # FIX W7: 'role' existed but nothing enforced it, so tenants could post listings.
    return user.is_superuser or user.role in ('owner', 'admin')


def _parse_price(raw, name):
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValidationError({name: 'Must be a number.'}) from None
    if not value.is_finite() or value < 0:
        raise ValidationError({name: 'Must be a non-negative number.'})
    return value


# ------------------------------------------------------------------ views

@api_view(['GET'])
@permission_classes([AllowAny])
def property_list(request):
    """Public listing with search, filters, price range, sorting and pagination.

    FIX W1: `property_list` was defined twice in this file. Python keeps the last
    definition, which
      * filtered on status='avaliable' (typo) -> always returned an empty list,
      * used `city_icontains` (one underscore) -> HTTP 500 when ?city= was sent,
      * applied the `state` filter to the city column,
    and the first definition (search, price range, sorting) was dead code that
    also had typos (`main_price`, `price_get`, `request.GET('max_price')`).
    """
    params = request.query_params

    # FIX W11: prefetch images so listing N properties is not 1 + N queries.
    queryset = Property.objects.filter(status='available').prefetch_related('images')

    search = params.get('search')
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search)
            | Q(city__icontains=search)
            | Q(sector__icontains=search)
            | Q(area__icontains=search)
        )

    for field in ('state', 'city', 'area', 'property_type', 'listing_type'):
        value = params.get(field)
        if value:
            queryset = queryset.filter(**{f'{field}__iexact': value})

    min_price = params.get('min_price')
    max_price = params.get('max_price')
    low = _parse_price(min_price, 'min_price') if min_price else None
    high = _parse_price(max_price, 'max_price') if max_price else None
    if low is not None and high is not None and low > high:
        raise ValidationError({'min_price': 'min_price cannot be greater than max_price.'})
    if low is not None:
        queryset = queryset.filter(price__gte=low)
    if high is not None:
        queryset = queryset.filter(price__lte=high)

    sort = params.get('sort', 'newest')
    if sort not in SORT_OPTIONS:
        raise ValidationError({'sort': f'Choose one of: {", ".join(SORT_OPTIONS)}.'})
    queryset = queryset.order_by(SORT_OPTIONS[sort], '-id')

    return paginated_response(queryset, request, PropertySerializer)


@api_view(['GET'])
@permission_classes([AllowAny])  # FIX W2: detail was private (default IsAuthenticated)
def property_detail(request, pk):
    # FIX W2: the old body called paginator.paginate_query (no such method; the
    # real one is paginate_queryset) on a single object, so it could never succeed.
    try:
        property_obj = Property.objects.prefetch_related('images').get(pk=pk)
    except Property.DoesNotExist:
        return _not_found()

    return Response(PropertySerializer(property_obj, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_property(request):
    if not _can_list_properties(request.user):
        return Response(
            {'error': 'Only owners can create listings.'},
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = PropertySerializer(data=request.data, context={'request': request})

    if serializer.is_valid():
        # owner always comes from the token, never from the request body
        serializer.save(owner=request.user)
        PROPERTIES_CREATED.inc()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@throttle_classes([UploadThrottle])  # FIX S7: uploads are the most expensive request
def upload_property_image(request):
    serializer = PropertyImageUploadSerializer(data=request.data, context={'request': request})
    serializer.is_valid(raise_exception=True)

    property_obj = serializer.validated_data['property']

    # FIX W6: there was no ownership check, so any logged-in user could attach
    # images to anybody's listing.
    if property_obj.owner != request.user:
        return Response({'error': 'you are not allowed'}, status=status.HTTP_403_FORBIDDEN)

    if property_obj.images.count() >= MAX_IMAGES_PER_PROPERTY:
        return Response(
            {'error': f'A property can have at most {MAX_IMAGES_PER_PROPERTY} images.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer.save()
    IMAGE_UPLOADS.inc()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


# FIX W15: the view used PUT with partial=True, i.e. PATCH semantics under a PUT
# verb. Both verbs are accepted now and both are partial updates.
@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def update_property(request, pk):
    property_obj, error = _get_property(pk)
    if error:
        return error

    if property_obj.owner != request.user:
        return Response({'error': 'you are not allowed'}, status=status.HTTP_403_FORBIDDEN)

    serializer = PropertySerializer(
        property_obj, data=request.data, partial=True, context={'request': request}
    )

    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_property(request, pk):
    property_obj, error = _get_property(pk)
    if error:
        return error

    if property_obj.owner != request.user:
        return Response({'error': 'you are not allowed'}, status=status.HTTP_403_FORBIDDEN)

    property_obj.delete()
    return Response({'message': 'Property deleted successfully'})


@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def mark_property_sold(request, pk):
    property_obj, error = _get_property(pk)
    if error:
        return error

    if property_obj.owner != request.user:
        return Response({'error': 'Unauthorized'}, status=status.HTTP_403_FORBIDDEN)

    property_obj.status = 'sold'
    property_obj.save(update_fields=['status', 'updated_at'])
    PROPERTIES_SOLD.inc()

    return Response({'message': 'Property marked as sold'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def owner_dashboard(request):
    owner = request.user

    # one aggregate query instead of three separate COUNT queries
    stats = Property.objects.filter(owner=owner).aggregate(
        total=Count('id'),
        available=Count('id', filter=Q(status='available')),
        sold=Count('id', filter=Q(status='sold')),
    )

    return Response({
        'total_properties': stats['total'],
        'available_properties': stats['available'],
        'sold_properties': stats['sold'],
        'total_inquiries': Inquiry.objects.filter(property__owner=owner).count(),
    })

# FIX W14: removed `recent_properties`: it was never routed and returned every
# property (including sold ones) with no pagination.
