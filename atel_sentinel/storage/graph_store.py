"""NetworkX Knowledge Graph generator for astronomical transients, facilities, and citations."""

from typing import Dict, Any, List
from loguru import logger
import networkx as nx
from atel_sentinel.models.atel import ATelExtractionResult


class KnowledgeGraphBuilder:
    def __init__(self):
        self.graph = nx.DiGraph()

    def add_extraction(self, extraction: ATelExtractionResult):
        """Adds an extraction result into the graph with typed nodes and edges."""
        atel_node = f"ATel:{extraction.telegram_number}"
        self.graph.add_node(
            atel_node,
            node_type="ATel",
            label=f"ATel #{extraction.telegram_number}",
            title=extraction.title,
            published_at=extraction.published_at
        )

        # Link Sources
        for src in extraction.sources:
            src_node = f"Source:{src.canonical_id}"
            self.graph.add_node(
                src_node,
                node_type="Source",
                label=src.primary_name,
                source_type=src.source_type or "Unknown"
            )
            self.graph.add_edge(atel_node, src_node, relation="REPORTS_ON")

            # Link Aliases
            for alias in src.aliases:
                if alias.name != src.canonical_id:
                    alias_node = f"Alias:{alias.name}"
                    self.graph.add_node(alias_node, node_type="Alias", label=alias.name, catalog=alias.catalog)
                    self.graph.add_edge(src_node, alias_node, relation="HAS_ALIAS")

        # Link Facilities
        for obs in extraction.observations:
            for fac in obs.facilities:
                fac_node = f"Facility:{fac.name}"
                self.graph.add_node(fac_node, node_type="Facility", label=fac.name, regime=fac.regime)
                self.graph.add_edge(atel_node, fac_node, relation="OBSERVED_WITH")

        # Link Topics
        for topic in extraction.topics.uat_concepts:
            topic_node = f"Topic:{topic.name}"
            self.graph.add_node(topic_node, node_type="Topic", label=topic.name, uat_id=topic.uat_id)
            self.graph.add_edge(atel_node, topic_node, relation="TAGGED_WITH")

        # Link Citations
        for ref_num in extraction.citations.referenced_atels:
            ref_node = f"ATel:{ref_num}"
            if not self.graph.has_node(ref_node):
                self.graph.add_node(ref_node, node_type="ATel", label=f"ATel #{ref_num}")
            self.graph.add_edge(atel_node, ref_node, relation="REFERENCES")

        logger.debug(f"Graph updated. Total nodes: {self.graph.number_of_nodes()}, edges: {self.graph.number_of_edges()}")

    def to_cytoscape_json(self) -> List[Dict[str, Any]]:
        """Converts graph to Cytoscape/Vis.js compatible JSON format."""
        elements = []
        for node, data in self.graph.nodes(data=True):
            elements.append({
                "data": {
                    "id": node,
                    "label": data.get("label", node),
                    "node_type": data.get("node_type", "General")
                }
            })
        for u, v, data in self.graph.edges(data=True):
            elements.append({
                "data": {
                    "source": u,
                    "target": v,
                    "relation": data.get("relation", "LINKED_TO")
                }
            })
        return elements

    def hydrate_from_duckdb(self):
        """Rebuilds the in-memory knowledge graph from persisted DuckDB raw_json extractions.

        This ensures the graph survives process restarts and is available to
        external consumers like the Marimo scientific explorer.
        """
        import json
        import duckdb
        from atel_sentinel.config import settings

        try:
            with duckdb.connect(str(settings.DUCKDB_PATH), read_only=True) as conn:
                rows = conn.execute("SELECT raw_json FROM atels WHERE raw_json IS NOT NULL").fetchall()

            if not rows:
                return

            for (raw_json_str,) in rows:
                try:
                    data = json.loads(raw_json_str)
                    extraction = ATelExtractionResult.model_validate(data)
                    self.add_extraction(extraction)
                except Exception:
                    continue

            logger.info(f"Hydrated knowledge graph from DuckDB: {self.graph.number_of_nodes()} nodes, {self.graph.number_of_edges()} edges")
        except Exception as e:
            logger.debug(f"Graph hydration skipped (DuckDB may be empty): {e}")


graph_builder = KnowledgeGraphBuilder()
graph_builder.hydrate_from_duckdb()
