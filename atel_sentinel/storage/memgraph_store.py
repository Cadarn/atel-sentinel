"""Memgraph in-memory streaming Knowledge Graph connector & Cypher query engine."""

from typing import List, Dict, Any, Optional
from loguru import logger
from neo4j import GraphDatabase, Driver
from atel_sentinel.config import settings
from atel_sentinel.models.atel import ATelExtractionResult
from atel_sentinel.models.topic import EmergingTopicCandidate


class MemgraphStore:
    def __init__(
        self,
        host: Optional[str] = None,
        port: Optional[int] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
    ):
        self.host = host or settings.MEMGRAPH_HOST
        self.port = port or settings.MEMGRAPH_PORT
        self.user = user or settings.MEMGRAPH_USER
        self.password = password or settings.MEMGRAPH_PASSWORD
        self.uri = f"bolt://{self.host}:{self.port}"
        self._driver: Optional[Driver] = None
        self._connected = False

    def get_driver(self) -> Optional[Driver]:
        """Lazy-initializes connection to Memgraph instance."""
        if not settings.ENABLE_MEMGRAPH_SYNC:
            return None

        if self._driver is None:
            try:
                auth = (self.user, self.password) if self.user else None
                self._driver = GraphDatabase.driver(self.uri, auth=auth)
                # Verify connectivity
                self._driver.verify_connectivity()
                self._connected = True
                logger.info(f"Connected to Memgraph Knowledge Graph instance at {self.uri}")
            except Exception as e:
                self._connected = False
                logger.debug(f"Memgraph service not detected at {self.uri} ({e}). Using NetworkX local graph.")
                self._driver = None
        return self._driver

    def is_connected(self) -> bool:
        """Returns true if live Memgraph instance is reachable."""
        driver = self.get_driver()
        return self._connected and driver is not None

    def sync_extraction(self, extraction: ATelExtractionResult) -> bool:
        """Synchronizes an ATel extraction and all entity relationships into Memgraph via Cypher."""
        driver = self.get_driver()
        if not driver:
            return False

        try:
            with driver.session() as session:
                # 1. Upsert ATel Node
                session.run(
                    """
                    MERGE (a:ATel {telegram_number: $telegram_number})
                    SET a.title = $title, a.published_at = $published_at, a.model_used = $model_used
                    """,
                    telegram_number=extraction.telegram_number,
                    title=extraction.title,
                    published_at=extraction.published_at,
                    model_used=extraction.model_used,
                )

                # 2. Upsert Sources and Aliases
                for src in extraction.sources:
                    ra = src.coordinates.ra_deg if src.coordinates else None
                    dec = src.coordinates.dec_deg if src.coordinates else None

                    session.run(
                        """
                        MERGE (s:Source {canonical_id: $canonical_id})
                        SET s.primary_name = $primary_name, s.source_type = $source_type,
                            s.ra_deg = $ra, s.dec_deg = $dec
                        WITH s
                        MATCH (a:ATel {telegram_number: $telegram_number})
                        MERGE (a)-[:REPORTS_ON]->(s)
                        """,
                        canonical_id=src.canonical_id,
                        primary_name=src.primary_name,
                        source_type=src.source_type or "Transient",
                        ra=ra,
                        dec=dec,
                        telegram_number=extraction.telegram_number,
                    )

                    for alias in src.aliases:
                        if alias.name != src.canonical_id:
                            session.run(
                                """
                                MERGE (al:Alias {name: $name})
                                SET al.catalog = $catalog
                                WITH al
                                MATCH (s:Source {canonical_id: $canonical_id})
                                MERGE (s)-[:HAS_ALIAS]->(al)
                                """,
                                name=alias.name,
                                catalog=alias.catalog,
                                canonical_id=src.canonical_id,
                            )

                # 3. Upsert Facilities
                for obs in extraction.observations:
                    for fac in obs.facilities:
                        session.run(
                            """
                            MERGE (f:Facility {name: $name})
                            SET f.regime = $regime
                            WITH f
                            MATCH (a:ATel {telegram_number: $telegram_number})
                            MERGE (a)-[:OBSERVED_WITH]->(f)
                            """,
                            name=fac.name,
                            regime=fac.regime,
                            telegram_number=extraction.telegram_number,
                        )

                # 4. Upsert Topics
                for topic in extraction.topics.uat_concepts:
                    session.run(
                        """
                        MERGE (t:Topic {name: $name})
                        SET t.uat_id = $uat_id, t.path = $path
                        WITH t
                        MATCH (a:ATel {telegram_number: $telegram_number})
                        MERGE (a)-[:TAGGED_WITH]->(t)
                        """,
                        name=topic.name,
                        uat_id=topic.uat_id,
                        path=topic.hierarchical_path,
                        telegram_number=extraction.telegram_number,
                    )

                # 5. Upsert Citations
                for ref_num in extraction.citations.referenced_atels:
                    session.run(
                        """
                        MERGE (ref:ATel {telegram_number: $ref_num})
                        WITH ref
                        MATCH (a:ATel {telegram_number: $telegram_number})
                        MERGE (a)-[:REFERENCES]->(ref)
                        """,
                        ref_num=ref_num,
                        telegram_number=extraction.telegram_number,
                    )

            logger.info(f"Streamed ATel #{extraction.telegram_number} to Memgraph Cypher Knowledge Graph")
            return True
        except Exception as e:
            logger.warning(f"Memgraph sync error for ATel #{extraction.telegram_number}: {e}")
            return False

    def sync_emerging_topic(self, topic: EmergingTopicCandidate) -> bool:
        """Adds an emerging scientific concept node into Memgraph."""
        driver = self.get_driver()
        if not driver:
            return False

        try:
            with driver.session() as session:
                session.run(
                    """
                    MERGE (e:EmergingTopic {name: $name})
                    SET e.acronym = $acronym, e.description = $desc, e.novelty_score = $nov
                    """,
                    name=topic.candidate_name,
                    acronym=topic.acronym or "",
                    desc=topic.description,
                    nov=topic.novelty_score,
                )
            return True
        except Exception as e:
            logger.warning(f"Failed to sync Emerging Topic to Memgraph: {e}")
            return False

    def execute_cypher(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Executes a custom Cypher query against Memgraph and returns formatted result records."""
        driver = self.get_driver()
        if not driver:
            return []

        try:
            with driver.session() as session:
                result = session.run(query, parameters or {})
                return [record.data() for record in result]
        except Exception as e:
            logger.warning(f"Cypher query execution error: {e}")
            return []

    def export_cypher_script(self, extractions: List[ATelExtractionResult]) -> str:
        """Generates a complete standalone Cypher script for importing into Memgraph Lab."""
        lines = [
            "// ====================================================================",
            "// ATel-Sentinel Cypher Knowledge Graph Import Script for Memgraph",
            "// Generated for Memgraph Lab (http://localhost:3000) or cypher-shell",
            "// ====================================================================\n",
        ]

        for ext in extractions:
            title_escaped = ext.title.replace("'", "\\'")
            lines.append(
                f"MERGE (a_{ext.telegram_number}:ATel {{telegram_number: {ext.telegram_number}}})\n"
                f"  ON CREATE SET a_{ext.telegram_number}.title = '{title_escaped}', "
                f"a_{ext.telegram_number}.published_at = '{ext.published_at}';"
            )

            for src in ext.sources:
                c_id = src.canonical_id.replace("'", "\\'")
                p_name = src.primary_name.replace("'", "\\'")
                s_type = (src.source_type or "Transient").replace("'", "\\'")
                ra_val = src.coordinates.ra_deg if src.coordinates else "null"
                dec_val = src.coordinates.dec_deg if src.coordinates else "null"

                lines.append(
                    f"MERGE (s_{src.canonical_id.replace(' ', '_').replace('-', '_')}:Source {{canonical_id: '{c_id}'}})\n"
                    f"  ON CREATE SET s_{src.canonical_id.replace(' ', '_').replace('-', '_')}.primary_name = '{p_name}', "
                    f"s_{src.canonical_id.replace(' ', '_').replace('-', '_')}.source_type = '{s_type}', "
                    f"s_{src.canonical_id.replace(' ', '_').replace('-', '_')}.ra_deg = {ra_val}, "
                    f"s_{src.canonical_id.replace(' ', '_').replace('-', '_')}.dec_deg = {dec_val};\n"
                    f"MATCH (a:ATel {{telegram_number: {ext.telegram_number}}}), (s:Source {{canonical_id: '{c_id}'}})\n"
                    f"MERGE (a)-[:REPORTS_ON]->(s);"
                )

                for alias in src.aliases:
                    if alias.name != src.canonical_id:
                        al_name = alias.name.replace("'", "\\'")
                        lines.append(
                            f"MERGE (al_{alias.name.replace(' ', '_').replace('-', '_')}:Alias {{name: '{al_name}', catalog: '{alias.catalog}'}});\n"
                            f"MATCH (s:Source {{canonical_id: '{c_id}'}}), (al:Alias {{name: '{al_name}'}})\n"
                            f"MERGE (s)-[:HAS_ALIAS]->(al);"
                        )

            for obs in ext.observations:
                for fac in obs.facilities:
                    f_name = fac.name.replace("'", "\\'")
                    lines.append(
                        f"MERGE (f_{fac.name.replace(' ', '_')}:Facility {{name: '{f_name}', regime: '{fac.regime}'}});\n"
                        f"MATCH (a:ATel {{telegram_number: {ext.telegram_number}}}), (f:Facility {{name: '{f_name}'}})\n"
                        f"MERGE (a)-[:OBSERVED_WITH]->(f);"
                    )

            for topic in ext.topics.uat_concepts:
                t_name = topic.name.replace("'", "\\'")
                lines.append(
                    f"MERGE (t_{topic.uat_id}:Topic {{name: '{t_name}', uat_id: '{topic.uat_id}'}});\n"
                    f"MATCH (a:ATel {{telegram_number: {ext.telegram_number}}}), (t:Topic {{uat_id: '{topic.uat_id}'}})\n"
                    f"MERGE (a)-[:TAGGED_WITH]->(t);"
                )

            for ref in ext.citations.referenced_atels:
                lines.append(
                    f"MERGE (ref_{ref}:ATel {{telegram_number: {ref}}});\n"
                    f"MATCH (a:ATel {{telegram_number: {ext.telegram_number}}}), (ref:ATel {{telegram_number: {ref}}})\n"
                    f"MERGE (a)-[:REFERENCES]->(ref);"
                )

        return "\n".join(lines)


memgraph_store = MemgraphStore()
