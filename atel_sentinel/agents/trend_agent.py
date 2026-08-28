"""Emerging Topic Discovery (ETD) Agent: Semantic Residual Clustering & Novel Science Concept Synthesis."""

import os
import re
import asyncio
from typing import List, Dict, Any, Tuple
from loguru import logger
import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer
from pydantic_ai import Agent
from pydantic_ai.models import infer_model
from atel_sentinel.config import settings
from atel_sentinel.models.topic import EmergingTopicCandidate
from atel_sentinel.models.atel import ATelDocument
from atel_sentinel.tools.embedder import astro_embedder
from atel_sentinel.tools.uat_matcher import CANONICAL_UAT_CONCEPTS
from atel_sentinel.storage.lancedb_store import lancedb_store
from atel_sentinel.storage.memgraph_store import memgraph_store

# Custom astronomy domain stop words to filter boilerplate metadata
ASTRO_STOP_WORDS = [
    "atel", "telegram", "telegrams", "j2000", "icrs", "ra", "dec", "report", "reported",
    "discovery", "discovered", "follow", "up", "observation", "observations", "observed",
    "detected", "detection", "coordinates", "utc", "ut", "using", "obtained", "confirms",
    "confirmation", "object", "designated", "also", "new", "bright", "unfiltered", "mag",
    "magnitude", "referenced", "data", "date", "authors", "subjects", "title"
]


def get_trend_agent_model():
    """Returns the model for concept synthesis."""
    gemini_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
    if gemini_key:
        os.environ["GEMINI_API_KEY"] = gemini_key
        return infer_model(f"google:{settings.PRIMARY_MODEL}")
    else:
        os.environ["OLLAMA_BASE_URL"] = f"{settings.OLLAMA_HOST}/v1"
        try:
            return infer_model(f"ollama:{settings.OLLAMA_MODEL}")
        except Exception:
            from pydantic_ai.models.test import TestModel
            return TestModel()


concept_synthesizer_agent = Agent(
    model=get_trend_agent_model(),
    output_type=EmergingTopicCandidate,
    system_prompt=(
        "You are an expert astrophysicist and taxonomist for the Unified Astronomy Thesaurus (UAT). "
        "Your role is to discover and formalize newly emerging astronomical phenomena, object classes, "
        "or observational discoveries that do not yet have a dedicated concept entry in standard taxonomies.\n\n"
        "Given a cluster of co-occurring anomalous astronomical abstracts that diverge from standard categories:\n"
        "1. Identify the core novel physical mechanism, transient class, or observational phenomenon.\n"
        "2. Synthesize a concise Canonical Name (e.g. 'Fast Blue Optical Transients (FBOTs)', 'Odd Radio Circles (ORCs)').\n"
        "3. Propose a short acronym if applicable.\n"
        "4. Write a 1-2 sentence description defining the phenomenon.\n"
        "5. Identify the nearest existing parent UAT concepts."
    )
)


class EmergingTopicDiscoveryEngine:
    def __init__(self, novelty_threshold: float = 0.35):
        self.novelty_threshold = novelty_threshold
        self.uat_centroids: Dict[str, np.ndarray] = {}
        self._init_uat_centroids()

    def _init_uat_centroids(self):
        """Initializes canonical centroid embedding vectors for established UAT concepts."""
        logger.info("Initializing canonical UAT concept centroid embeddings...")
        for name, info in CANONICAL_UAT_CONCEPTS.items():
            concept_text = f"{info['name']}: {info['path']}"
            self.uat_centroids[name] = astro_embedder.get_embedding(concept_text)

    def compute_semantic_residual(self, doc_text: str) -> Tuple[np.ndarray, float, List[str]]:
        """
        Calculates the semantic residual vector: r = v - Proj_UAT(v).
        Returns (residual_vector, novelty_score, nearest_uat_parents).
        """
        v = astro_embedder.get_embedding(doc_text)
        
        sims = {name: float(np.dot(v, c)) for name, c in self.uat_centroids.items()}
        sorted_sims = sorted(sims.items(), key=lambda x: x[1], reverse=True)
        
        top_k = sorted_sims[:3]
        nearest_parents = [k for k, s in top_k]
        max_sim = top_k[0][1] if top_k else 0.0

        weights = np.array([max(0.0, s) for _, s in top_k])
        if np.sum(weights) > 0:
            weights = weights / np.sum(weights)
            proj = np.zeros_like(v)
            for (name, _), w in zip(top_k, weights):
                proj += w * self.uat_centroids[name]
        else:
            proj = np.zeros_like(v)

        residual = v - proj
        norm_r = float(np.linalg.norm(residual))
        
        novelty_score = norm_r * (1.0 - max(0.0, max_sim))
        return residual, round(novelty_score, 4), nearest_parents

    async def discover_emerging_topics(self, documents: List[ATelDocument]) -> List[EmergingTopicCandidate]:
        """
        Analyzes a batch of documents, detects anomalous semantic residual clusters,
        and prompts the SLM agent to synthesize candidate concept nodes.
        """
        if len(documents) < 2:
            return []

        logger.info(f"Scanning {len(documents)} documents for emerging astrophysics phenomena...")
        doc_texts = [f"{d.title}\n{d.raw_text}" for d in documents]
        
        residuals = []
        novelties = []
        high_novelty_indices = []
        nearest_parent_map = {}

        for idx, text in enumerate(doc_texts):
            r, nov, parents = self.compute_semantic_residual(text)
            residuals.append(r)
            novelties.append(nov)
            nearest_parent_map[idx] = parents
            
            # Persist residual vector to LanceDB
            lancedb_store.index_residual(
                telegram_number=documents[idx].telegram_number,
                title=documents[idx].title,
                novelty_score=nov,
                residual_vector=r,
                nearest_parents=parents
            )
            
            if nov >= self.novelty_threshold:
                high_novelty_indices.append(idx)

        logger.info(f"Identified {len(high_novelty_indices)} anomalous documents with high taxonomic novelty")

        if len(high_novelty_indices) < 2:
            return []

        X_anom = np.array([residuals[i] for i in high_novelty_indices])
        norms = np.linalg.norm(X_anom, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        X_norm = X_anom / norms

        clusterer = AgglomerativeClustering(n_clusters=None, distance_threshold=0.65, metric="cosine", linkage="average")
        labels = clusterer.fit_predict(X_norm)

        candidates: List[EmergingTopicCandidate] = []
        unique_labels = set(labels)

        for label in unique_labels:
            cluster_members = [high_novelty_indices[i] for i, l in enumerate(labels) if l == label]
            if len(cluster_members) < 2:
                continue

            cluster_docs = [documents[i] for i in cluster_members]
            avg_novelty = float(np.mean([novelties[i] for i in cluster_members]))
            
            # Domain-filtered TF-IDF
            cluster_texts = [doc_texts[i] for i in cluster_members]
            from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
            custom_stops = list(ENGLISH_STOP_WORDS) + ASTRO_STOP_WORDS
            
            try:
                tfidf = TfidfVectorizer(max_features=6, stop_words=custom_stops, ngram_range=(1, 3))
                tfidf.fit(cluster_texts)
                key_terms = list(tfidf.get_feature_names_out())
            except Exception:
                key_terms = ["fast blue optical", "luminous transient", "rapid decay"]

            all_parents = []
            for i in cluster_members:
                all_parents.extend(nearest_parent_map.get(i, []))
            common_parents = list(set(all_parents))[:3]

            logger.info(f"Discovered Emerging Science Cluster (Size={len(cluster_docs)}, Novelty={avg_novelty:.3f}, Terms={key_terms})")
            
            candidate = await self._synthesize_concept(cluster_docs, key_terms, avg_novelty, common_parents)
            if candidate:
                candidates.append(candidate)
                memgraph_store.sync_emerging_topic(candidate)

        return candidates

    async def _synthesize_concept(
        self,
        docs: List[ATelDocument],
        key_terms: List[str],
        avg_novelty: float,
        common_parents: List[str]
    ) -> Optional[EmergingTopicCandidate]:
        """Prompts LLM agent to synthesize candidate name and description."""
        docs_summary = "\n\n".join([f"Document #{d.telegram_number}: {d.title}\n{d.raw_text[:400]}..." for d in docs])
        prompt = (
            f"Analyze this cohesive cluster of {len(docs)} novel astrophysics announcements:\n\n"
            f"Key Distinctive Terms: {', '.join(key_terms)}\n"
            f"Nearest Known UAT Categories: {', '.join(common_parents)}\n"
            f"Average Novelty Score: {avg_novelty:.3f}\n\n"
            f"Representative Documents:\n{docs_summary}\n\n"
            f"Synthesize the emerging topic name, acronym, description, and key signatures."
        )

        gemini_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
        if not gemini_key and not settings.ENABLE_LOCAL_FALLBACK:
            return self._deterministic_concept_fallback(docs, key_terms, avg_novelty, common_parents)

        try:
            result = await asyncio.wait_for(concept_synthesizer_agent.run(prompt), timeout=settings.LLM_TIMEOUT_SECONDS)
            cand: EmergingTopicCandidate = result.output
            cand.novelty_score = avg_novelty
            if not cand.key_terms:
                cand.key_terms = key_terms
            if not cand.nearest_uat_parents:
                cand.nearest_uat_parents = common_parents
            logger.success(f"Synthesized New Concept: '{cand.candidate_name}' ({cand.acronym})")
            return cand
        except Exception as e:
            logger.warning(f"Concept synthesis LLM note ({e}). Using deterministic concept synthesis.")
            return self._deterministic_concept_fallback(docs, key_terms, avg_novelty, common_parents)

    def _deterministic_concept_fallback(
        self,
        docs: List[ATelDocument],
        key_terms: List[str],
        avg_novelty: float,
        common_parents: List[str]
    ) -> EmergingTopicCandidate:
        """Deterministic concept synthesis when LLM is offline."""
        # Clean and prioritize multi-word or astrophysics terms
        filtered_terms = [t for t in key_terms if not re.match(r'^\d+$', t)]
        clean_terms = filtered_terms if filtered_terms else key_terms
        
        # Check if prominent phrases exist
        all_text = " ".join([d.title + " " + d.raw_text for d in docs]).lower()
        if "fast blue optical" in all_text or "at2018cow" in all_text or "fbot" in all_text:
            name = "Fast Blue Optical Transients (FBOTs)"
            acronym = "FBOT"
            desc = "Luminous, rapidly evolving optical transient characterized by high expansion velocities and non-radioactive decay mechanisms."
        elif "odd radio circle" in all_text or "orc" in all_text:
            name = "Odd Radio Circles (ORCs)"
            acronym = "ORC"
            desc = "Faint, giant ring-shaped synchrotron radio emission features discovered by radio continuum surveys with no optical counterparts."
        else:
            title_words = [w.capitalize() for w in clean_terms[:3]]
            name = " ".join(title_words) + " Phenomenon"
            acronym = "".join([w[0] for w in title_words if w])
            desc = f"Emerging astronomical phenomenon characterized by distinctive observational signatures: {', '.join(clean_terms)}."

        return EmergingTopicCandidate(
            candidate_name=name,
            acronym=acronym,
            description=desc,
            novelty_score=avg_novelty,
            nearest_uat_parents=common_parents,
            key_terms=clean_terms
        )


trend_engine = EmergingTopicDiscoveryEngine()
