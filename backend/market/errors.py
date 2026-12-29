import logging
from rest_framework.views import exception_handler as drf_handler
from rest_framework.response import Response
logger = logging.getLogger(__name__)
def exception_handler(exc, context):
    response = drf_handler(exc, context)
    if response is None:
        logger.exception('Unhandled API error', exc_info=exc)
        return Response({'detail':'An unexpected error occurred. Please try again.'}, status=500)
    return response
