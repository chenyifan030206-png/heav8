"""Visibility is based on phase and shared study, recipe and build IDs."""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Observation:
    study_id: str
    recipe_id: str
    build_id: str
    track_id: str
    specimen_id: str
    measurement_id: str
    measurement_type: str
    manufacturing_scale: str
    observed_mask: bool
    observation_uncertainty: float
    source_locator: str
    value: float


def visible(kind: Literal["pre","post_track","post_build"], context, query, train_builds):
    allowed = {"pre": (), "post_track": ("single_track",),
               "post_build": ("single_track","multilayer")}
    return tuple(o for o in context if o.observed_mask and o.measurement_id != query.measurement_id
                 and (((o.study_id,o.build_id) in train_builds
                       and (o.study_id,o.build_id) != (query.study_id,query.build_id)) or
                       (o.study_id == query.study_id and o.recipe_id == query.recipe_id
                        and o.build_id == query.build_id and o.manufacturing_scale in allowed[kind]
                        and o.measurement_type in ("geometry","state_proxy")) ))
