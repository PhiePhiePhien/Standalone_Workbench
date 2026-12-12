class ReportedFailure(Exception):
    """A feature can supply a structured failure without exposing raw exceptions."""

    def __init__(self, code, message, output):
        super().__init__(message)
        self.error = {"code": code, "message": message}
        self.output = output
