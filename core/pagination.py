from rest_framework.pagination import PageNumberPagination


class StandardPagination(PageNumberPagination):
    """?page=2&page_size=20 (page_size is capped at 50)."""

    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 50


def paginated_response(queryset, request, serializer_class):
    """Paginate a queryset inside a function-based view.

    FIX W11: PAGE_SIZE in settings only applies to generic class-based views,
    so every function-based list endpoint used to return the whole table.
    """
    paginator = StandardPagination()
    page = paginator.paginate_queryset(queryset, request)
    data = serializer_class(page, many=True, context={'request': request}).data
    return paginator.get_paginated_response(data)
