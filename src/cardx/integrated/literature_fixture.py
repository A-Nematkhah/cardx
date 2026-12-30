def proposals(g, *, floor_m=-0.5):
    return {
        f"slot_{i}": dict(
            schema_version="h4_modular_v1",
            components=[
                dict(component="progress_delta@1", weight=(g * 3 + i) / 10, params={}),
                dict(
                    component="clearance_linear@1",
                    weight=0.1 * (i + 1),
                    params=dict(margin_m=0.3, floor_m=floor_m),
                ),
            ],
        )
        for i in range(3)
    }


def fixed_response(prompt):
    """Local mock provider. Fixed outputs remain independent of measured scores."""
    from cardx.integrated.external_llm_interface import parse_json_strict

    request = parse_json_strict(prompt)
    previous = request["previous"]
    generation = request["generation"]
    if (previous is None and generation != 1) or (
        previous is not None and previous["generation"] != generation - 1
    ):
        raise ValueError("Nonconsecutive proposal feedback")
    return proposals(generation, floor_m=0.0)
