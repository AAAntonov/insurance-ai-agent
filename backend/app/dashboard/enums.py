from enum import StrEnum


class FeedbackRating(StrEnum):
    POSITIVE = "positive"
    NEGATIVE = "negative"


class FeedbackReason(StrEnum):
    INCORRECT = "incorrect"
    INCOMPLETE = "incomplete"
    OUTDATED_SOURCE = "outdated_source"
    NO_SOURCE = "no_source"
    UNCLEAR = "unclear"
    WRONG_ROUTE = "wrong_route"
    OTHER = "other"


class TimeseriesInterval(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
