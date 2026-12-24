"""Business rules. Override values in config.json when supplied."""
from pathlib import Path
import json

DEFAULTS = {
  "cross_sell_rules": {"Firewall": ["Backup", "Authentication"], "VPN": ["Monitoring"], "Backup": ["Monitoring"]},
  "compatibility": {}, "upgrade_relationships": {},
  "expired_entitlement_counts_as_owned": False,
  "ineligible_statuses": ["inactive", "suspended", "churned"],
  "high_matching_score_threshold": 70,
  "weights": {"rule_relevance": 0.35, "profile_similarity": 0.30, "purchase_history": 0.20, "gap_relevance": 0.15}
}

def load_rules(path: str | Path = "rule_config.json") -> dict:
    p = Path(path)
    if not p.exists(): return DEFAULTS.copy()
    with p.open(encoding="utf-8") as f: overrides = json.load(f)
    result = DEFAULTS.copy(); result.update(overrides)
    return result
