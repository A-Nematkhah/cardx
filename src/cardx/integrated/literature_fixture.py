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
