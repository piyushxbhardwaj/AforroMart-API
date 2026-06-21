import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """
    Custom exception handler to standardize API error formats and log 500 errors.
    """
    response = exception_handler(exc, context)

    if response is not None:
        # Standardize validation / general DRF errors
        if isinstance(response.data, dict):
            response.data['status_code'] = response.status_code
        else:
            response.data = {
                'errors': response.data,
                'status_code': response.status_code
            }
    else:
        # Unhandled backend exceptions (e.g. DB errors outside transaction, Python runtime errors)
        logger.exception("Unhandled server exception: %s", str(exc))
        response = Response(
            {
                'detail': "A server error occurred. Please try again later.",
                'status_code': status.HTTP_500_INTERNAL_SERVER_ERROR
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    return response
