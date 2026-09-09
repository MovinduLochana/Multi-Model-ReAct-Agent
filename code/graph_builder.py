"""
Knowledge Graph Builder & Traversal Engine for Ashen Era Lore Master.

Extracts structured entities (Characters, Factions, Locations, Relics, Accords, Conflicts, Creatures)
and multi-hop relationships from wiki dossiers, codices, and chronicles.
Persists the graph using NetworkX (local JSON) with optional export to Neo4j.
Provides multi-hop relationship traversal for Sub-track 1B.
"""

import os
import re
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Set
import difflib
import networkx as nx

import config

logger = logging.getLogger("GraphBuilder")

# Regex patterns for markdown parsing
WIKILINK_PATTERN = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")
INFOBOX_ROW_PATTERN = re.compile(r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")


def clean_name(name: str) -> str:
    """Cleans wikilinks and surrounding punctuation from entity names."""
    n = re.sub(r"[\[\]]", "", name).strip()
    return n


def infer_entity_type(filename: str, infobox: Dict[str, str], text: str) -> str:
    """Infers the canonical type of an entity based on infobox keys, filename, and content."""
    fl = filename.lower()
    keys = {k.lower() for k in infobox.keys()}

    if any(k in keys for k in ("born", "role", "place of service")):
        return "Character"
    if any(k in keys for k in ("organization type", "seat", "known members")):
        return "Faction"
    if any(k in keys for k in ("region", "garrison strength", "classification", "ruler")):
        return "Location"
    if "accord" in fl or "treaty" in fl or "compact" in fl:
        return "Accord"
    if "war" in fl or "purge" in fl or "siege" in fl or "reckoning" in fl:
        return "Conflict"
    if any(x in fl for x in ("chalice", "crown", "blade", "sceptre", "lantern", "aegis", "diadem", "gauntlet", "psalter", "edge")):
        return "Artifact"
    if any(x in fl for x in ("revenant", "lurker", "wyrm", "leviathan", "colossus", "wraith", "chitin", "stag")):
        return "Creature"

    # Secondary heuristic from infobox fields
    if "member of" in keys:
        return "Character"
    if "doctrine" in keys:
        return "Faction"

    return "Entity"


class AshenKnowledgeGraph:
    """
    Manages the multi-hop knowledge graph using NetworkX.
    Supports building from source files, saving/loading to JSON,
    querying multi-hop paths, and optional syncing to Neo4j.
    """

    def __init__(self, persist_path: Optional[Path] = None):
        self.persist_path = persist_path or config.KG_PERSIST_PATH
        self.graph = nx.MultiDiGraph()
        self._name_lookup: Dict[str, str] = {}  # lowercased name -> canonical node id

    def add_entity(
        self,
        node_id: str,
        entity_type: str,
        source_file: str,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Adds or updates an entity node in the graph."""
        canonical_id = clean_name(node_id)
        if not canonical_id:
            return

        existing = self.graph.nodes.get(canonical_id, {})
        props = {
            "name": canonical_id,
            "type": entity_type,
            "source_file": source_file,
            **(metadata or {}),
        }
        # Keep existing attributes if already set
        merged = {**existing, **props}
        self.graph.add_node(canonical_id, **merged)
        self._name_lookup[canonical_id.lower()] = canonical_id

    def add_relation(
        self,
        source: str,
        relation: str,
        target: str,
        weight: float = 1.0,
        evidence: str = "",
    ):
        """Adds a directed relationship between two entities."""
        src = clean_name(source)
        dst = clean_name(target)
        if not src or not dst or src.lower() == dst.lower():
            return

        # Ensure target node exists
        if not self.graph.has_node(dst):
            self.graph.add_node(dst, name=dst, type="Entity", source_file="inferred")
            self._name_lookup[dst.lower()] = dst

        # Ensure source node exists
        if not self.graph.has_node(src):
            self.graph.add_node(src, name=src, type="Entity", source_file="inferred")
            self._name_lookup[src.lower()] = src

        self.graph.add_edge(
            src,
            dst,
            relation=relation.upper(),
            weight=weight,
            evidence=evidence,
        )

    def find_node(self, query_name: str) -> Optional[str]:
        """Finds the canonical node ID using exact, substring, or fuzzy matching."""
        q = clean_name(query_name).strip().lower()
        if not q:
            return None

        # 1. Exact match
        if q in self._name_lookup:
            return self._name_lookup[q]

        # 2. Substring match
        for k, canonical in self._name_lookup.items():
            if q == k or q in k or k in q:
                return canonical

        # 3. Fuzzy match
        matches = difflib.get_close_matches(q, list(self._name_lookup.keys()), n=1, cutoff=0.6)
        if matches:
            return self._name_lookup[matches[0]]

        return None

    def traverse(
        self,
        entity_name: str,
        relationship_depth: int = 2,
        max_results_per_depth: int = 15,
    ) -> Dict[str, Any]:
        """
        Performs breadth-first traversal up to relationship_depth.
        Returns a structured dictionary of 1-hop and multi-hop connections with node attributes.
        """
        canonical_node = self.find_node(entity_name)
        if not canonical_node or not self.graph.has_node(canonical_node):
            return {
                "found": False,
                "queried_name": entity_name,
                "message": f"Entity '{entity_name}' not found in the Ashen Era knowledge graph.",
                "available_suggestions": difflib.get_close_matches(
                    entity_name.lower(), list(self._name_lookup.keys()), n=3, cutoff=0.4
                ),
            }

        node_data = self.graph.nodes[canonical_node]
        visited_nodes: Set[str] = {canonical_node}
        current_layer: List[str] = [canonical_node]
        layers: List[List[Dict[str, Any]]] = []

        for d in range(1, relationship_depth + 1):
            next_layer: List[str] = []
            layer_edges: List[Dict[str, Any]] = []

            for u in current_layer:
                # Outgoing edges
                for v in self.graph.successors(u):
                    edges_data = self.graph.get_edge_data(u, v)
                    for _, edge_props in edges_data.items():
                        rel = edge_props.get("relation", "CONNECTED_TO")
                        target_info = self.graph.nodes.get(v, {})
                        layer_edges.append({
                            "depth": d,
                            "source": u,
                            "relation": rel,
                            "target": v,
                            "direction": "outgoing",
                            "target_type": target_info.get("type", "Entity"),
                            "target_metadata": {
                                k: v_val
                                for k, v_val in target_info.items()
                                if k not in ("name", "type")
                            },
                        })
                    if v not in visited_nodes:
                        visited_nodes.add(v)
                        next_layer.append(v)

                # Incoming edges
                for u_prev in self.graph.predecessors(u):
                    edges_data = self.graph.get_edge_data(u_prev, u)
                    for _, edge_props in edges_data.items():
                        rel = edge_props.get("relation", "CONNECTED_TO")
                        source_info = self.graph.nodes.get(u_prev, {})
                        layer_edges.append({
                            "depth": d,
                            "source": u_prev,
                            "relation": rel,
                            "target": u,
                            "direction": "incoming",
                            "target_type": source_info.get("type", "Entity"),
                            "target_metadata": {
                                k: v_val
                                for k, v_val in source_info.items()
                                if k not in ("name", "type")
                            },
                        })
                    if u_prev not in visited_nodes:
                        visited_nodes.add(u_prev)
                        next_layer.append(u_prev)

            if layer_edges:
                layers.append(layer_edges[:max_results_per_depth])
            current_layer = next_layer
            if not current_layer:
                break

        return {
            "found": True,
            "entity": canonical_node,
            "type": node_data.get("type", "Entity"),
            "source_file": node_data.get("source_file", "unknown"),
            "attributes": {
                k: v for k, v in node_data.items() if k not in ("name", "type", "source_file")
            },
            "traversal_depth": relationship_depth,
            "connections_by_depth": layers,
        }

    def format_traversal_as_markdown(self, result: Dict[str, Any]) -> str:
        """Formats graph traversal results into a clean markdown dossier for LLM consumption."""
        if not result.get("found"):
            msg = result.get("message", "Entity not found.")
            sugg = result.get("available_suggestions", [])
            if sugg:
                msg += f" Did you mean: {', '.join(sugg)}?"
            return msg

        lines = [
            f"=== Knowledge Graph Traversal: '{result['entity']}' (Type: {result['type']}) ===",
            f"Source Record: {result.get('source_file')}",
        ]

        attrs = result.get("attributes", {})
        if attrs:
            attr_strs = [f"{k}: {v}" for k, v in attrs.items() if v]
            if attr_strs:
                lines.append(f"Properties: {' | '.join(attr_strs)}")

        layers = result.get("connections_by_depth", [])
        for i, layer in enumerate(layers, 1):
            lines.append(f"\n--- Connections at Depth {i} ---")
            for conn in layer:
                if conn.get("direction") == "outgoing":
                    target_meta = ""
                    meta_dict = conn.get("target_metadata", {})
                    if meta_dict:
                        meta_items = [f"{k}={v}" for k, v in meta_dict.items() if v and isinstance(v, (str, int))]
                        if meta_items:
                            target_meta = f" ({', '.join(meta_items[:2])})"
                    lines.append(
                        f"  * [{conn['source']}] --({conn['relation']})--> [{conn['target']}] "
                        f"<{conn['target_type']}>{target_meta}"
                    )
                else:
                    lines.append(
                        f"  * [{conn['source']}] <{conn['target_type']}> --({conn['relation']})--> [{conn['target']}]"
                    )

        return "\n".join(lines)

    def save(self, filepath: Optional[Path] = None):
        """Serializes graph to a JSON file."""
        path = filepath or self.persist_path
        path.parent.mkdir(parents=True, exist_ok=True)
        data = nx.node_link_data(self.graph)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.info("Knowledge Graph saved with %d nodes and %d edges to %s", self.graph.number_of_nodes(), self.graph.number_of_edges(), path)

    def load(self, filepath: Optional[Path] = None) -> bool:
        """Loads graph from a JSON file."""
        path = filepath or self.persist_path
        if not path.exists():
            return False
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.graph = nx.node_link_graph(data, directed=True, multigraph=True)
            self._name_lookup = {
                self.graph.nodes[n].get("name", str(n)).lower(): self.graph.nodes[n].get("name", str(n))
                for n in self.graph.nodes
            }
            logger.info("Loaded Knowledge Graph with %d nodes and %d edges from %s", self.graph.number_of_nodes(), self.graph.number_of_edges(), path)
            return True
        except Exception as e:
            logger.error("Failed to load knowledge graph from %s: %s", path, str(e))
            return False

    def export_to_neo4j(self, uri: str, user: str, password: str) -> bool:
        """Exports graph nodes and relationships to a remote or local Neo4j database."""
        try:
            from neo4j import GraphDatabase
            driver = GraphDatabase.driver(uri, auth=(user, password))
            with driver.session() as session:
                # Clear existing nodes or create constraint
                for node_id, data in self.graph.nodes(data=True):
                    ntype = data.get("type", "Entity").replace(" ", "_")
                    name = data.get("name", node_id)
                    source = data.get("source_file", "")
                    session.run(
                        f"MERGE (n:{ntype} {{name: $name}}) SET n.source_file = $source",
                        name=name,
                        source=source,
                    )

                for u, v, k, edge_data in self.graph.edges(data=True, keys=True):
                    rel = edge_data.get("relation", "CONNECTED_TO").replace(" ", "_").upper()
                    session.run(
                        f"MATCH (a {{name: $u}}), (b {{name: $v}}) MERGE (a)-[r:{rel}]->(b)",
                        u=u,
                        v=v,
                    )
            driver.close()
            logger.info("Successfully exported knowledge graph to Neo4j at %s", uri)
            return True
        except Exception as e:
            logger.error("Neo4j export failed: %s", str(e))
            return False

    def traverse_neo4j(self, entity_name: str, relationship_depth: int = 2) -> Dict[str, Any]:
        """Traverses the Knowledge Graph directly via Neo4j Aura using Cypher."""
        if not config.NEO4J_URI or not config.NEO4J_PASSWORD:
            logger.warning("Neo4j credentials not found; falling back to local NetworkX graph.")
            return self.traverse(entity_name, relationship_depth=relationship_depth)

        driver = None
        try:
            from neo4j import GraphDatabase
            driver = GraphDatabase.driver(config.NEO4J_URI, auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD))
            with driver.session() as session:
                clean_target = clean_name(entity_name).lower()
                # 1. Match canonical node by exact or case-insensitive match
                match_res = session.run(
                    "MATCH (n) WHERE toLower(n.name) = $name RETURN n.name AS name, labels(n) AS labels, n.source_file AS source LIMIT 1",
                    name=clean_target,
                ).single()

                if not match_res:
                    # Case-insensitive substring match
                    partial_matches = list(session.run(
                        "MATCH (n) WHERE toLower(n.name) CONTAINS $name RETURN n.name AS name, labels(n) AS labels, n.source_file AS source LIMIT 5",
                        name=clean_target,
                    ))
                    if not partial_matches:
                        return self.traverse(entity_name, relationship_depth=relationship_depth)
                    match_res = partial_matches[0]

                canonical_name = match_res["name"]
                labels = match_res["labels"] or ["Entity"]
                ntype = labels[0]
                source_file = match_res.get("source") or "neo4j_aura"

                # 2. Outgoing and incoming relationships up to depth
                depth = max(1, min(int(relationship_depth), 3))
                edges_res = list(session.run(
                    "MATCH (a {name: $name})-[r]->(b) "
                    "RETURN a.name AS src, type(r) AS rel, b.name AS tgt, labels(b) AS tgt_labels LIMIT 30",
                    name=canonical_name,
                ))

                layer_edges = []
                for rec in edges_res:
                    t_lbl = rec["tgt_labels"] or ["Entity"]
                    layer_edges.append({
                        "depth": 1,
                        "source": rec["src"],
                        "relation": rec["rel"],
                        "target": rec["tgt"],
                        "direction": "outgoing",
                        "target_type": t_lbl[0],
                        "target_metadata": {},
                    })

                return {
                    "found": True,
                    "entity": canonical_name,
                    "type": ntype,
                    "source_file": source_file,
                    "attributes": {},
                    "traversal_depth": depth,
                    "connections_by_depth": [layer_edges] if layer_edges else [],
                }
        except Exception as err:
            logger.error("Neo4j traversal error: %s. Falling back to local NetworkX.", err)
            return self.traverse(entity_name, relationship_depth=relationship_depth)
        finally:
            if driver:
                try:
                    driver.close()
                except Exception:
                    pass


def build_knowledge_graph_from_archives() -> AshenKnowledgeGraph:
    """
    Parses all wiki files, codexes, and ephemera across the data directories
    to construct a comprehensive multi-hop Knowledge Graph.
    """
    kg = AshenKnowledgeGraph()

    # Collect all markdown wiki files
    wiki_files: List[Path] = []
    for d in config.DEFAULT_DATA_DIRS:
        if d.exists():
            for md_file in d.glob("*.md"):
                if md_file not in wiki_files:
                    wiki_files.append(md_file)

    logger.info("Building Knowledge Graph from %d markdown dossiers...", len(wiki_files))

    for filepath in wiki_files:
        try:
            content = filepath.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue

        # Extract title
        title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        if not title_match:
            continue
        entity_name = clean_name(title_match.group(1).strip())

        # Extract Infobox
        infobox: Dict[str, str] = {}
        for row in INFOBOX_ROW_PATTERN.finditer(content):
            field, val = row.group(1).strip(), row.group(2).strip()
            if field.lower() not in ("field", "---") and val.lower() not in ("value", "---"):
                infobox[field] = val

        # Infer canonical type
        etype = infer_entity_type(filepath.name, infobox, content)

        # Metadata dictionary
        metadata: Dict[str, Any] = {}
        for f, v in infobox.items():
            fl = f.lower()
            if any(k in fl for k in ("role", "born", "garrison strength", "status", "organization type", "classification", "doctrine")):
                metadata[fl] = clean_name(v)

        kg.add_entity(
            node_id=entity_name,
            entity_type=etype,
            source_file=filepath.name,
            metadata=metadata,
        )

        # Extract Relationships from Infobox
        for field, raw_value in infobox.items():
            f_lower = field.lower()
            targets = [clean_name(t) for t in WIKILINK_PATTERN.findall(raw_value)]
            if not targets and ";" in raw_value:
                targets = [clean_name(t) for t in raw_value.split(";") if clean_name(t)]
            elif not targets and raw_value.strip():
                # Handle plain text infobox values without brackets (e.g. 'The Ashen Vanguard')
                cleaned_val = clean_name(raw_value)
                if cleaned_val and not any(k in f_lower for k in ("born", "founded", "strength", "classification", "type", "doctrine", "status")):
                    targets = [cleaned_val]

            # Map field to relation
            relation = None
            if "member of" in f_lower or "allegiance" in f_lower:
                relation = "MEMBER_OF"
            elif "known members" in f_lower:
                relation = "HAS_MEMBER"
            elif "seat" in f_lower:
                relation = "SEATED_AT"
            elif "region" in f_lower:
                relation = "LOCATED_IN"
            elif "ruler" in f_lower:
                relation = "RULED_BY"
            elif "place of service" in f_lower or "serves at" in f_lower:
                relation = "SERVES_AT"
            elif "belligerent in" in f_lower:
                relation = "BELLIGERENT_IN"
            elif "personnel" in f_lower:
                relation = "HAS_PERSONNEL"
            elif "held by" in f_lower or "wielded by" in f_lower:
                relation = "HELD_BY"

            if relation:
                for target in targets:
                    if relation == "HAS_MEMBER":
                        # Reverse link target is member of entity
                        kg.add_relation(target, "MEMBER_OF", entity_name, evidence=f"Infobox: {field}")
                        kg.add_relation(entity_name, "HAS_MEMBER", target, evidence=f"Infobox: {field}")
                    elif relation == "HAS_PERSONNEL":
                        kg.add_relation(target, "SERVES_AT", entity_name, evidence=f"Infobox: {field}")
                        kg.add_relation(entity_name, "HAS_PERSONNEL", target, evidence=f"Infobox: {field}")
                    else:
                        kg.add_relation(entity_name, relation, target, evidence=f"Infobox: {field}")

        # Extract general wikilink associations in body text
        body_links = [clean_name(m) for m in WIKILINK_PATTERN.findall(content)]
        for link in set(body_links):
            if link and link.lower() != entity_name.lower():
                # Check if an edge already exists
                if not kg.graph.has_edge(entity_name, link):
                    kg.add_relation(entity_name, "MENTIONS", link, weight=0.5, evidence="Wikilink")

    # Persist to disk
    kg.save()

    # Optional Neo4j export if credentials present
    if config.NEO4J_URI and config.NEO4J_PASSWORD:
        kg.export_to_neo4j(config.NEO4J_URI, config.NEO4J_USERNAME, config.NEO4J_PASSWORD)

    return kg


# Global singleton instance of knowledge graph
_GLOBAL_KG: Optional[AshenKnowledgeGraph] = None


def get_knowledge_graph() -> AshenKnowledgeGraph:
    """Returns the cached global Knowledge Graph instance, loading or building if necessary."""
    global _GLOBAL_KG
    if _GLOBAL_KG is None:
        kg = AshenKnowledgeGraph()
        if not kg.load():
            logger.info("Knowledge Graph cache not found. Building fresh from archives...")
            kg = build_knowledge_graph_from_archives()
        _GLOBAL_KG = kg
    return _GLOBAL_KG


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Build and query Ashen Era Knowledge Graph")
    parser.add_argument("--build", action="store_true", help="Rebuild graph from archive documents")
    parser.add_argument("--query", type=str, help="Query entity connections")
    parser.add_argument("--depth", type=int, default=2, help="Traversal depth (default: 2)")
    args = parser.parse_args()

    if args.build:
        print("[Knowledge Graph]: Rebuilding from archive dossiers...")
        kg_inst = build_knowledge_graph_from_archives()
        print(f"[Knowledge Graph]: Built successfully with {kg_inst.graph.number_of_nodes()} nodes and {kg_inst.graph.number_of_edges()} edges.")
    else:
        kg_inst = get_knowledge_graph()

    if args.query:
        print(f"\n[Traversal Query]: {args.query} (depth={args.depth})")
        res = kg_inst.traverse(args.query, relationship_depth=args.depth)
        print(kg_inst.format_traversal_as_markdown(res))
    else:
        print(f"\nKnowledge Graph Active: {kg_inst.graph.number_of_nodes()} nodes, {kg_inst.graph.number_of_edges()} edges.")
