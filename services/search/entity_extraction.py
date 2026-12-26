"""Entity extraction helpers shared by search runtime."""
from __future__ import annotations

import logging
import re
import os
from typing import List, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# NER model lazy loading (V27.6: PubMedBERT NER for gene/protein extraction)
# ---------------------------------------------------------------------------

_ner_model = None
_ner_tokenizer = None
_ner_device = None


def _load_ner_model():
    """V31.17: 改成用 scispacy 做 NER，不用 HuggingFace 模型。"""
    global _ner_model, _ner_tokenizer, _ner_device
    if _ner_model is None:
        import spacy
        logger.info(f"  📥 Loading scispacy NER model...")
        _ner_model = spacy.load("en_ner_bionlp13cg_md")
        _ner_tokenizer = None
        _ner_device = "cpu"
        logger.info(f"  ✅ scispacy NER model loaded")
    return _ner_model, _ner_tokenizer, _ner_device


def _ner_disabled() -> bool:
    import os

    if os.environ.get("SCIPAL_DISABLE_NER", "").strip() in {"1", "true", "yes"}:
        return True
    # scispacy model load costs ~30s on the hot path. Keep it opt-in; the
    # regex pass still extracts gene/protein symbols for normal queries.
    return os.environ.get("SCIPAL_ENABLE_NER", "").strip() not in {
        "1", "true", "yes"
    }


def _extract_genes_with_ner(text: str) -> List[str]:
    """
    V31.17: Extract gene/protein entities using scispacy NER model.
    Returns list of gene names found in text.
    """
    try:
        nlp, _, _ = _load_ner_model()

        # Predict
        doc = nlp(text)

        # Extract entities (只保留基因/蛋白/细胞相关的)
        entities = []
        for ent in doc.ents:
            # scispacy 的实体类型：
            # GENE_OR_GENE_PRODUCT：基因/蛋白
            # CELL：细胞
            # 我们主要要基因/蛋白
            if ent.label_ in ["GENE_OR_GENE_PRODUCT", "PROTEIN"]:
                entities.append(ent.text)

        # 去重
        entities = list(set(entities))

        return entities

        return entities

    except Exception as e:
        logger.warning(f"  ⚠️ NER extraction failed: {e}, falling back to rule-based")
        return []


# ---------------------------------------------------------------------------
# Entity extraction (rule-based fallback, no NLP library needed)
# ---------------------------------------------------------------------------

# Common English stop words that are never "key entities"
STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "must", "shall", "can", "need", "dare",
    "to", "of", "in", "for", "on", "with", "at", "by", "from", "as",
    "into", "through", "during", "before", "after", "above", "below",
    "between", "out", "off", "over", "under", "again", "further", "then",
    "once", "and", "but", "or", "nor", "not", "so", "yet", "both",
    "either", "neither", "each", "every", "all", "any", "few", "more",
    "most", "other", "some", "such", "no", "only", "own", "same", "than",
    "too", "very", "just", "because", "if", "when", "where", "how", "what",
    "which", "who", "whom", "this", "that", "these", "those", "it", "its",
    "i", "me", "my", "we", "our", "you", "your", "he", "him", "his",
    "she", "her", "they", "them", "their", "about", "up", "also",
    "how does", "what is", "what are", "explain", "describe", "summarize",
    "review", "discuss", "compare", "contrast", "analyze", "analyse",
    "role", "mechanism", "pathway", "function", "effect", "impact",
    "regulation", "signaling", "signalling", "response", "immune",
    "cell", "cells", "gene", "genes", "protein", "proteins",
    "paper", "papers", "study", "studies", "research", "article",
    "show", "shows", "shown", "found", "find", "finds", "report",
    "reported", "demonstrate", "demonstrated", "suggest", "suggested",
    "indicate", "indicated", "prove", "proved", "shown",
    "type", "types", "kind", "kinds", "way", "ways", "method", "methods",
    "use", "used", "using", "via", "through", "across", "within",
    "between", "among", "against", "around", "along", "behind", "beyond",
    # 普通动词和形容词
    "regulate", "regulates", "regulating", "regulated",
    "promote", "promotes", "promoting", "promoted",
    "inhibit", "inhibits", "inhibiting", "inhibited",
    "induce", "induces", "inducing", "induced",
    "activate", "activates", "activating", "activated",
    "express", "expresses", "expressing", "expressed",
    "bind", "binds", "binding", "bound",
    # 普通器官和疾病名（单独的词太宽泛）
    "breast", "liver", "lung", "colon", "tumor", "tumour",
    "cancer", "carcinoma", "tissue", "patient", "patients",
}

# Gene/protein name pattern: uppercase letters + digits, e.g. STAT1, JAK2,
# TNNT1, IFN-gamma, IL-27, PD-L1
GENE_PROTEIN_RE = re.compile(
    r"\b[A-Z]{2,}[A-Z0-9-]*\b"  # STAT1, JAK2, PD-L1
    r"|\b[A-Z]{2,}-(?:alpha|beta|gamma|lambda|kappa|epsilon)\b"  # IFN-gamma
    r"|\b(?:IL|IFN|TNF|TGF|VEGF|EGF|FGF|HGF|PDGF|IGF|NGF|BDNF|GDNF|"
    r"CNTF|LIF|OSM|CT|CLC|GCSF|GMCSF|MCSF|EPO|TPO|GH|PRL|LEP|ANGPTL|"
    r"SEMA|NETRIN|SLIT|ROBO|DLL|JAG|NOTCH|WNT|FZD|LRP|DKK|SFRP|RSPO|"
    r"BMP|GDF|NODAL|LEFTY|CERBERUS|CHORDIN|NOGGIN|FOLLISTATIN|GREMLIN)\b"
)

# Method/technique keywords
METHOD_KEYWORDS = {
    "single-cell", "single cell", "rna-seq", "rnaseq", "scrna-seq",
    "mass cytometry", "cytof", "flow cytometry", "western blot", "pcr",
    "qpcr", "elisa", "microarray", "crispr", "knockout", "knockdown",
    "immunohistochemistry", "ihc", "immunofluorescence", "if",
    "co-immunoprecipitation", "coip", "chip-seq", "atac-seq", "hic",
    "proteomics", "genomics", "transcriptomics", "metabolomics",
    "machine learning", "deep learning", "neural network", "random forest",
    "support vector machine", "svm", "clustering", "pca", "umap", "tsne",
    "differential expression", "gene set enrichment", "gsea", "pathway analysis",
}


def extract_key_entities(query: str) -> List[str]:
    """
    Extract key entities from a query (gene/protein names + method keywords
    + significant non-stop-word terms).

    V27.6:优先用 NER 模型提取基因实体，失败了再用基于规则的方法兜底。

    Returns a deduplicated list of entity strings, most specific first.
    """
    q = query.strip()
    entities: List[str] = []
    seen: Set[str] = set()

    def add(e: str):
        e = e.strip().rstrip(".,;:!?")
        if e and e.lower() not in STOP_WORDS and len(e) > 1 and e.lower() not in seen:
            seen.add(e.lower())
            entities.append(e)

    # 1. Gene/protein names (highest priority)
    # V33.20: regex first — loading the scispacy model costs ~87 s on the hot
    # path; skip it when the rule-based pass already found a gene/protein token
    # or when SCIPAL_DISABLE_NER is set.
    regex_genes = [m.group(0) for m in GENE_PROTEIN_RE.finditer(q)]
    ner_genes = []
    if not regex_genes and not _ner_disabled():
        ner_genes = _extract_genes_with_ner(q)
    for gene in ner_genes:
        add(gene)

    # 2. 基于规则的基因名提取（兜底）
    for gene in regex_genes:
        add(gene)

    # 3. Method keywords
    q_lower = q.lower()
    for kw in METHOD_KEYWORDS:
        if kw in q_lower:
            add(kw)

    # 4. Capitalized multi-word terms (e.g. "JAK-STAT pathway", "interferon
    #    gamma", "type I interferon") — capture consecutive capitalized words
    cap_phrases = re.findall(
        r"\b(?:[A-Z][a-z]+(?:-[A-Z]?[a-z]+)?\s+){1,3}[A-Z][a-z]+\b", q)
    for phrase in cap_phrases:
        # Filter out phrases that are mostly stop words
        words = phrase.lower().split()
        content_words = [w for w in words if w not in STOP_WORDS]
        if len(content_words) >= 1:
            add(phrase)

    # 5. Remaining significant single words (nouns-ish: length > 3, not stop)
    for word in re.findall(r"\b[a-zA-Z][a-zA-Z-]{3,}\b", q):
        w_lower = word.lower()
        if w_lower not in STOP_WORDS and w_lower not in seen:
            # Only add if it looks like a content word (not a common verb/adj)
            if not w_lower.endswith(("ing", "ed")) or w_lower in METHOD_KEYWORDS:
                add(word)

    return entities


# ---------------------------------------------------------------------------
# Agentic Searcher
# ---------------------------------------------------------------------------
