from rest_framework import exceptions
from rest_framework.views import exception_handler


class ProfileNotFound(exceptions.APIException):
    status_code = 404
    default_detail = "No se encontro el perfil de Steam solicitado."
    default_code = "profile_not_found"


class ExternalServiceError(exceptions.APIException):
    status_code = 502
    default_detail = "El servicio externo devolvio una respuesta no valida."
    default_code = "external_service_error"


class ExternalServiceTimeout(exceptions.APIException):
    status_code = 504
    default_detail = "El servicio externo excedio el tiempo de espera."
    default_code = "external_service_timeout"


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        error = {
            "code": "validation_error",
            "message": "La solicitud contiene datos no validos.",
            "details": response.data,
        }
    else:
        detail = response.data.get("detail", response.data)
        code = getattr(exc, "default_code", "request_error")
        error = {
            "code": str(code),
            "message": str(detail),
        }

    response.data = {"error": error}
    return response
