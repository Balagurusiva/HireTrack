import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler
from rest_framework.views import set_rollback

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Custom exceptions — raise these from views/services; the handler formats them.
# ---------------------------------------------------------------------------

class ConflictError(APIException):
    """409: the request clashes with existing data (e.g. duplicate application)."""
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This conflicts with existing data."
    default_code = "conflict"


# ---------------------------------------------------------------------------
# Global exception handler — wired up via REST_FRAMEWORK["EXCEPTION_HANDLER"].
# ---------------------------------------------------------------------------

def custom_exception_handler(exc, context):
    # 1. Let DRF build its normal response (handles APIException, Http404, PermissionDenied).
    response = drf_exception_handler(exc, context)

    # 2. DRF returned None -> not an API error, it's an unexpected bug.
    if response is None:
        view = context.get("view")
        logger.exception(
            "Unhandled error in %s", view.__class__.__name__ if view else "unknown view"
        )
        set_rollback()  # undo any half-finished DB writes from this request
        return Response(
            {
                "error": {
                    "code": "server_error",
                    "message": "Something went wrong. Please try again later.",
                    "details": None,
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # 3. Known error -> reshape into our standard envelope, keep status + headers.
    response.data = {"error": _build_error(exc, response.data)}
    return response


def _build_error(exc, data):
    # Field-level validation errors: keep DRF's {field: [messages]} as details.
    if isinstance(exc, ValidationError):
        return {"code": "validation_error", "message": "Invalid input.", "details": data}

    if isinstance(data, dict):
        message = data.get("detail", "Request failed.")
        details = data.get("messages")  # SimpleJWT puts per-token info here
    else:
        message, details = data, None

    return {"code": _error_code(exc, data), "message": str(message), "details": details}


def _error_code(exc, data):
    # SimpleJWT includes its own code, e.g. "token_not_valid".
    if isinstance(data, dict) and isinstance(data.get("code"), str):
        return data["code"]
    # DRF exceptions carry a code, e.g. "not_authenticated", "no_active_account".
    if isinstance(exc, APIException):
        codes = exc.get_codes()
        if isinstance(codes, str):
            return codes
    # Plain Django exceptions that DRF converts for us.
    if isinstance(exc, Http404):
        return "not_found"
    if isinstance(exc, DjangoPermissionDenied):
        return "permission_denied"
    return "error"
