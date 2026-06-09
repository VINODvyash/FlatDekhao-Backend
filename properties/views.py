from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework import status
from .models import Property, PropertyImage

from .serializers import (
    PropertySerializer,
    PropertyImageSerializer
)
from django.db.models import Q

# from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import permission_classes
from inquiries.models import Inquiry
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import (
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
    AllowAny
)

from rest_framework.decorators import permission_classes


#Property list

@api_view(['GET'])
@permission_classes([AllowAny])
def property_list(request):
    properties = Property.objects.filter() #.order_by('-created_at')

    #SEARCH
    search = request.GET.get('search')

    if search:
        properties = properties.filter(
            Q(title__icontains=search) |
            Q(city__icontains=search) |
            Q(sector__icontains=search)
        )

          # -------------------------------
    # FILTER : STATE
    # -------------------------------

    state = request.GET.get('state')

    if state:
        properties = properties.filter(
            state__iexact=state
        )

    # -------------------------------
    # FILTER : CITY
    # -------------------------------

    city = request.GET.get('city')

    if city:
        properties = properties.filter(
            city__iexact=city
        )


        #FILTER: Listing type(rent or sale)
    listing_type = request.GET.get('listing_type')

    # if listing_type:
    #     properties = properties.filter(listing_type=listing_type)

    #     #FILTER: Price range
    #     min_price = request.GET.get('min_price')
    #     max_price = request.GET.get('max_price')

    #     if min_price and max_price:
    #         properties = properties.filter(
    #             price_gte=min_price,
    #             price_lte=max_price

    #         )


    min_price = request.GET.get('main_price')
    max_price = request.GET('max_price')

    if min_price:
        properties = properties.filter(
            price_get=max_price
        )

                    #SORTING
        sort = request.GET.get('sort')

        if sort == 'price_low':
            properties = properties.order_by('price')

        elif sort == 'price_high':
            properties = properties.order_by('-price')

        elif sort == 'newest':
            properties = properties.order_by('-id')


        serializer = PropertySerializer(properties, many=True)
        return Response(serializer.data)






#Property detail

@api_view(['GET'])
def property_detail(request, pk):
    try:
        property = Property.objects.get(id=pk)
    except Property.DoesNotExists:
        return Response(
            {'error': 'Property not found'},
            status=status.HTTP_404_NOT_FOUND
        )
    
    paginator = PageNumberPagination()
    paginator.page_size = 5

    result_page = paginator.paginate_query(
        property,
        request
    )


    serializer = PropertySerializer(
        result_page,
        many=True
    )

    return paginator.get_paginated_response(
        serializer.data
    )
    
    
    # serializer = PropertySerializer(property)
    # return Response(serializer.data)





#Create property

@api_view(['POST'])
@permission_classes([IsAuthenticatedOrReadOnly])
def create_property(request):

    serializer = PropertySerializer(
        data=request.data,
    )

    if serializer.is_valid():
        serializer.save(owner=request.user)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED
        )
    
    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )
        



#Upload property image

@api_view(['POST'])
@permission_classes([IsAuthenticatedOrReadOnly])
def upload_property_image(request):
    serializer = PropertyImageSerializer(
        data=request.data
    )

    if serializer.is_valid():
        serializer.save()

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED
        )
    
    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )



#Update property

@api_view(['PUT'])
@permission_classes([IsAuthenticatedOrReadOnly])
def update_property(request, pk):
    try:
        property = Property.objects.get(id=pk)
    except Property.DoesNotExists:
        return Response(
            {'error': 'Property not found'},
            status=status.HTTP_404_NOT_FOUND
        )
    
#OWNER CHECK
    if property.owner != request.user:
        return Response(
            {'error': 'you are not allowed'},
            status=status.HTTP_403_FORBIDDEN
        )
    serializer = PropertySerializer(
        property,
        data=request.data,
        partial=True
    )

    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    
    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


#DELETE PROPERTY
@api_view(['DELETE'])
@permission_classes([IsAuthenticatedOrReadOnly])
def delete_property(request, pk):
    try:
        property = Property.objects.get(id=pk)
    except Property.DoesNotExists:
        return Response(
            {'error': 'Property not found'},
            status=status.HTTP_404_NOT_FOUND
        )
    
    #OWNER CHECK
    if property.owner != request.user:
        return Response(
            {'error': 'you are not allowed'},
            status=status.HTTP_403_FORBIDDEN
        )
    property.delete()
    return Response(
        {'message': 'Property deleted succesfully'},
    )



#Property list

@api_view(['GET'])
@permission_classes([AllowAny])
def property_list(request):

    state = request.GET.get('state')
    city = request.GET.get('city')
    area = request.GET.get('area')
    properties = Property.objects.filter(
        status='avaliable',
    )

    if state:
        properties = properties.filter(
            city_icontains=state
        )

    if city:
        properties = properties.filter(
            city_icontains=city
        )

    if area:
        properties = properties.filter(
            area_icontains=area
        )

    serializer = PropertySerializer(
        properties,
        many=True
    )

    return Response(serializer.data)



#Mark property as sold

@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def mark_property_sold(request,pk):
    
    try:
        property = Property.objects.get(id=pk)

    except Property.DoesNotExists:

        return Response(
            {"error": "Property not found"},
            status=404
        )
    
    if property.owner != request.user:
        return Response(
            {"error": "Unauthorized"},
            status=403
        )
    
    property.status = 'sold'

    property.save()

    return Response({
        "message": "Property marked as sold"
    })


#Owner dashboard  

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def owner_dashboard(request):

    owner = request.user
    total_properties =  Property.objects.filter(
        owner=owner

    ).count()

    available_properties = Property.objects.filter(
        owner=owner,
        status='available'
    ).count()

    sold_properties = Property.objects.filter(
        owner=owner,
        status='sold'
    ).count()

    total_inquiries = Inquiry.objects.filter(
        property__owner=owner
    ).count()

    return Response({
        "total_properties": total_properties,
        "available_properties": available_properties,
        "sold_properties": sold_properties,
        "total_inquiries": total_inquiries
    })
     

@api_view(['GET'])
def recent_properties(request):

    properties = Property.objects.filter()

    serializer = PropertySerializer(
        properties,
        many=True
    )

    return Response(serializer.data)



# Create your views here.
