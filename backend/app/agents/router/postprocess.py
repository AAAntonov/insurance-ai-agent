from app.agents.router.enums import RouteType
from app.agents.router.exceptions import (
    RouterInvalidStructuredResponseError,
    RouterUnknownInsuranceTypeError,
    RouterUnknownMethodologistGroupError,
)
from app.agents.router.schemas import RouterAgentInput, RouterAgentOutput, RouterLLMOutput


def postprocess_router_output(
    llm_output: RouterLLMOutput,
    agent_input: RouterAgentInput,
) -> RouterAgentOutput:
    available_types = set(agent_input.available_insurance_types)
    group_ids = {
        str(g.get("id"))
        for g in agent_input.available_methodologist_groups
        if g.get("id")
    }
    insurance_to_group: dict[str, str] = {}
    for group in agent_input.available_methodologist_groups:
        gid = str(group.get("id", ""))
        for t in group.get("insurance_types", []):
            if isinstance(t, str):
                insurance_to_group[t] = gid

    insurance_type = llm_output.insurance_type
    if insurance_type and insurance_type not in available_types:
        raise RouterUnknownInsuranceTypeError(
            f"Неизвестный вид страхования в ответе модели: {insurance_type}"
        )

    methodologist_group = llm_output.methodologist_group
    if methodologist_group and methodologist_group not in group_ids:
        raise RouterUnknownMethodologistGroupError(
            f"Неизвестная группа методологов: {methodologist_group}"
        )

    route = llm_output.route
    warnings = list(llm_output.warnings)

    if route == RouteType.RETRIEVAL and not insurance_type:
        route = RouteType.CLARIFICATION
        warnings.append("Retrieval требует insurance_type; перенаправлено на clarification")

    if route == RouteType.METHODOLOGIST and insurance_type and not methodologist_group:
        methodologist_group = insurance_to_group.get(insurance_type)

    if route not in RouteType:
        raise RouterInvalidStructuredResponseError(f"Недопустимый route: {route}")

    return RouterAgentOutput(
        insurance_type=insurance_type,
        topic=llm_output.topic or "Без темы",
        route=route,
        methodologist_group=methodologist_group,
        requires_documents=llm_output.requires_documents,
        routing_confidence=llm_output.routing_confidence,
        reasoning_summary=llm_output.reasoning_summary,
        clarification_question=llm_output.clarification_question,
        warnings=warnings,
    )
