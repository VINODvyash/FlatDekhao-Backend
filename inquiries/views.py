from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.metrics import INQUIRIES_CREATED
from core.pagination import paginated_response
from core.throttles import InquiryThrottle

from .models import Inquiry
from .serializers import InquirySerializer


@api_view(['POST'])
@permission_classes([AllowAny])
@throttle_classes([InquiryThrottle])  # FIX W10: public endpoint, easy to spam
def create_inquiry(request):
    serializer = InquirySerializer(data=request.data)

    if serializer.is_valid():
        serializer.save()
        INQUIRIES_CREATED.inc()
        return Response(
            {'message': 'Inquiry submitted successfully'},
            status=status.HTTP_201_CREATED,
        )

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_inquiries(request):
    """FIX W5: this endpoint was AllowAny and returned EVERY inquiry
    (customer name, phone, email) to anonymous callers.

    Now: admins see everything, everyone else sees only inquiries on their own
    properties.
    """
    inquiries = Inquiry.objects.select_related('property').order_by('-created_at')

    user = request.user
    if not (user.is_superuser or user.role == 'admin'):
        inquiries = inquiries.filter(property__owner=user)

    return paginated_response(inquiries, request, InquirySerializer)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_inquiries(request):
    inquiries = (
        Inquiry.objects
        .filter(property__owner=request.user)
        .select_related('property')
        .order_by('-created_at')
    )
    return paginated_response(inquiries, request, InquirySerializer)
