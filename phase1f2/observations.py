"""Typed entity graph. Recipe equality confers no observation right."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Build:
    study: str
    recipe: str
    entity: str
    scale: str
    # Power, speed, mass rate, spot, overlap, layer interval.
    settings: tuple


@dataclass(frozen=True)
class Measurement:
    entity: Build
    specimen: str
    measurement: str
    target: str
    value: float
    observed: bool
    source_locator: str


@dataclass(frozen=True)
class Edge:
    track: Build
    build: Build
    source_locator: str


def visible(rows, query, training, edges, mode):
    if mode not in ("PRE_PROCESS","POST_TRACK","POST_BUILD"):
        raise ValueError("Unknown prediction mode")
    linked={e.track for e in edges if e.build==query and e.track.study==query.study
            and e.track.recipe==query.recipe and e.source_locator
            and e.track.scale=="track" and query.scale=="multilayer"}
    return [r for r in rows if r.observed and (
        (r.entity.study,r.entity.recipe) in training and
        (r.entity.study,r.entity.recipe)!=(query.study,query.recipe)
        or mode!="PRE_PROCESS" and r.entity in linked and r.target in ("geometry","area_dilution","depth_dilution","track_hv")
        or mode=="POST_BUILD" and r.entity==query and r.target in ("build_hv","defects"))]
