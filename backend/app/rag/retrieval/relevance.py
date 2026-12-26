"""Similarity-score filtering for retrieved nodes."""

from llama_index.core.schema import NodeWithScore


def filter_relevant_nodes(
    nodes: list[NodeWithScore], threshold: float | None
) -> list[NodeWithScore]:
    """Preserve ranked unique nodes and apply an optional score threshold."""

    filtered: list[NodeWithScore] = []
    seen_ids: set[str] = set()
    for item in nodes:
        node_id = item.node.node_id
        if node_id in seen_ids:
            continue
        if threshold is not None and (item.score is None or item.score < threshold):
            continue
        seen_ids.add(node_id)
        filtered.append(item)
    return filtered
