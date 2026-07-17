from app.knowledge.enums import KnowledgeStatus, RecommendedAction
from app.knowledge.models import Knowledge
from app.knowledge.store import keyword_similarity, load_knowledge_items


class DuplicateCandidate:
    def __init__(
        self,
        knowledge_id: str,
        title: str,
        score: float,
        reason: str,
        version: str,
        status: str,
    ):
        self.knowledge_id = knowledge_id
        self.title = title
        self.score = score
        self.reason = reason
        self.version = version
        self.status = status

    def model_dump(self) -> dict:
        return {
            "knowledge_id": self.knowledge_id,
            "title": self.title,
            "score": round(self.score, 4),
            "reason": self.reason,
            "version": self.version,
            "status": self.status,
        }


def find_duplicates(
    *,
    candidate_title: str,
    candidate_text: str,
    insurance_types: list[str],
    duplicate_threshold: float,
) -> list[DuplicateCandidate]:
    query = f"{candidate_title} {candidate_text}"
    results: list[DuplicateCandidate] = []
    for item in load_knowledge_items():
        if item.status in (KnowledgeStatus.ARCHIVED, KnowledgeStatus.REJECTED):
            continue
        if insurance_types and not any(t in item.insurance_types for t in insurance_types):
            continue
        corpus = f"{item.title} {item.text}"
        score = keyword_similarity(query, corpus)
        if score >= duplicate_threshold:
            reason = "keyword overlap"
            if candidate_title.lower() in item.title.lower() or item.title.lower() in candidate_title.lower():
                reason = "title similarity"
            results.append(
                DuplicateCandidate(
                    knowledge_id=item.id,
                    title=item.title,
                    score=score,
                    reason=reason,
                    version=item.version,
                    status=item.status.value,
                )
            )
    return sorted(results, key=lambda x: x.score, reverse=True)


def recommend_action(
    duplicates: list[DuplicateCandidate],
    *,
    merge_threshold: float,
    update_threshold: float,
) -> tuple[RecommendedAction, str | None]:
    if not duplicates:
        return RecommendedAction.CREATE_NEW, None
    best = duplicates[0]
    if best.score >= merge_threshold:
        return RecommendedAction.MERGE_WITH_EXISTING, best.knowledge_id
    if best.score >= update_threshold:
        return RecommendedAction.UPDATE_EXISTING, best.knowledge_id
    if best.score >= 0.55:
        return RecommendedAction.NEEDS_REVIEW, best.knowledge_id
    return RecommendedAction.CREATE_NEW, None
