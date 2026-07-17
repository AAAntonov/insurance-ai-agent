class DashboardError(Exception):
    pass


class DashboardAccessDeniedError(DashboardError):
    pass


class FeedbackAccessDeniedError(DashboardError):
    pass


class FeedbackNotAllowedError(DashboardError):
    pass
