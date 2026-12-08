"""Network topology design: validation, subnetting and routing."""

from .routing import connectivity_matrix, link_failure_analysis, shortest_path
from .subnet import addresses_overlap, analyze_ipv4, analyze_ipv6, vlsm_allocate
from .validate import validate_topology

__all__ = [
    "validate_topology",
    "analyze_ipv4",
    "analyze_ipv6",
    "vlsm_allocate",
    "addresses_overlap",
    "shortest_path",
    "connectivity_matrix",
    "link_failure_analysis",
]
