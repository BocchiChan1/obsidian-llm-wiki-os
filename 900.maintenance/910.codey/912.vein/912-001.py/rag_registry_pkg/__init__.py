#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""0-AI Quality-Ranked Outlink Folder-File RAG Registry package (v3: concepts, body keywords, 1-hop graph, similarity/dupes)."""
from __future__ import annotations

from .atlas import RINGS_JSON_PATH, get_atlas_payload, load_system_rings, print_atlas_cli, render_atlas_markdown
from .concepts import build_concept_thesaurus, load_concept_map, stem_ko_token
from .renderer import build_all
from .schema import CONCEPTS_JSON_PATH, DF_JSON_PATH, FTS_DB_PATH, META_JSON_PATH, RAG_REG_DIR, SHARD_BY_ID, SHARD_SPECS, TSV_INDEX_PATH
from .searcher import cmd_shard, expand_query_tokens, get_status, search_registry
from .similarity import find_near_duplicates, find_similar

__all__ = [
    "CONCEPTS_JSON_PATH",
    "DF_JSON_PATH",
    "FTS_DB_PATH",
    "META_JSON_PATH",
    "RAG_REG_DIR",
    "RINGS_JSON_PATH",
    "SHARD_BY_ID",
    "SHARD_SPECS",
    "TSV_INDEX_PATH",
    "build_all",
    "build_concept_thesaurus",
    "cmd_shard",
    "expand_query_tokens",
    "find_near_duplicates",
    "find_similar",
    "get_atlas_payload",
    "get_status",
    "load_concept_map",
    "load_system_rings",
    "print_atlas_cli",
    "render_atlas_markdown",
    "search_registry",
    "stem_ko_token",
]
