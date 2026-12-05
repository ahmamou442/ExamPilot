class AIServiceError(Exception):
    """The AI provider failed or returned something unusable.

    The API turns this into a 503 response with a readable message.
    """


class CourseGoneError(Exception):
    """The course was deleted (or its files are missing) while it was being used. Becomes a 404."""
