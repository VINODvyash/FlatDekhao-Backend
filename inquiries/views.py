from rest_framework.decorators import api_view, permission_classes
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from .models import Inquiry
from .serializers import InquirySerializer


@api_view(['POST'])
@permission_classes([AllowAny])
def create_inquiry(request):

    serializer = InquirySerializer(
        data=request.data

    )

    if serializer.is_valid():
        serializer.save()

        return Response(
             {
                "message": "Inquiry submitted successfully"
            },
            status=status.HTTP_201_CREATED

            # serializer.data,
            # status=status.HTTP_201_CREATED
        )
    
    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_inquiries(request):
    inquiries = Inquiry.objects.all()

    serializer = InquirySerializer(
        inquiries,
        many=True
    ) 
    return Response(serializer.data)



@api_view(['GET'])
def my_inquiries(request):

    inquiries = Inquiry.objects.filter(
        property__owner=request.user
    )

    serializer = InquirySerializer(
        inquiries,
        many=True
    )

    return Response(serializer.data)

# Create your views here.
