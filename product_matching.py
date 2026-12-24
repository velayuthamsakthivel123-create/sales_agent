"""Transparent, unsupervised customer/product relevance scoring (no fake labels)."""
from __future__ import annotations
import math, re
from collections import Counter

def _text(row):
    return " ".join(str(v) for k, v in row.items() if v and k.lower() not in {"product_id", "customer_id", "id"})

def _tokens(text): return Counter(re.findall(r"[a-z0-9]+", text.lower()))

def cosine(a, b):
    if not a or not b: return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    den = math.sqrt(sum(v*v for v in a.values()) * sum(v*v for v in b.values()))
    return dot / den if den else 0.0

def prepare_customer_features(customer, entitlements=(), transactions=()):
    return {"profile": _tokens(_text(customer)), "entitlements": list(entitlements), "transactions": list(transactions)}

def prepare_product_features(product): return {"profile": _tokens(_text(product))}

def create_customer_product_pairs(customers, products):
    return [(c, p) for c in customers for p in products]

def train_matching_model(*args, **kwargs):
    """No labeled outcomes are assumed; returns a documented similarity baseline."""
    return {"type": "cosine_similarity_baseline", "trained": False, "reason": "No labeled customer-product outcomes supplied"}

def calculate_matching_score(customer_features, product_features):
    return round(100 * cosine(customer_features["profile"], product_features["profile"]), 2)

def match_products_to_customers(customers, products, entitlements=(), transactions=()):
    result = {}
    for c in customers:
        cf = prepare_customer_features(c, entitlements, transactions)
        result[c.get("customer_id", "")] = {p.get("product_id", ""): calculate_matching_score(cf, prepare_product_features(p)) for p in products}
    return result
