"""Typed errors for the orchestrator."""
class OrchestratorError(Exception):
    code="orchestrator_error"
class ValidationError(OrchestratorError):
    code="validation_error"
class NotFoundError(OrchestratorError):
    code="not_found"
class ConflictError(OrchestratorError):
    code="conflict"
class SchedulingError(OrchestratorError):
    code="scheduling_error"
class DeploymentError(OrchestratorError):
    code="deployment_error"
class PermissionDenied(OrchestratorError):
    code="permission_denied"
class QuotaExceeded(OrchestratorError):
    code="quota_exceeded"
