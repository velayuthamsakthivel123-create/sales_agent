"""Rule-based cross-sell and upsell engine with explainable relevance ranking."""
from __future__ import annotations
import csv, json, hashlib
from pathlib import Path
from data_loader import load_datasets
from product_matching import match_products_to_customers
from rule_config import load_rules

def _norm(s): return str(s or "").strip().lower()
def _product_name(p): return p.get("product_name") or p.get("name") or p.get("product_id", "")

def _active(e, expired_counts):
    status = _norm(e.get("status"))
    # A missing status on an entitlement record is treated as active for legacy exports.
    return status in {"", "active", "current"} or (expired_counts and status == "expired")

def get_customer_products(customer_id, entitlements, expired_counts_as_owned=False):
    return {e.get("product_id") for e in entitlements if e.get("customer_id") == customer_id and e.get("product_id") and _active(e, expired_counts_as_owned)}

def identify_missing_products(customer_id, products, entitlements, expired_counts_as_owned=False):
    owned = get_customer_products(customer_id, entitlements, expired_counts_as_owned)
    return [p for p in products if p.get("product_id") not in owned]

def check_customer_eligibility(customer, rules):
    status = _norm(customer.get("status", "active"))
    return status not in {_norm(x) for x in rules.get("ineligible_statuses", [])}, ("Eligible" if status not in {_norm(x) for x in rules.get("ineligible_statuses", [])} else f"Customer status is {status}")

def check_product_compatibility(source_name, target_name, rules):
    compat = rules.get("compatibility", {})
    allowed = compat.get(source_name)
    return allowed is None or target_name in allowed

def _configured_pairs(mapping, products):
    names = {_product_name(p): p for p in products}
    ids = {p.get("product_id"): p for p in products}
    for source, targets in mapping.items():
        src = names.get(source) or ids.get(source)
        if src:
            for target in targets:
                dst = names.get(target) or ids.get(target)
                if dst: yield src, dst

def generate_cross_sell_recommendations(customer, products, entitlements, rules):
    owned = get_customer_products(customer.get("customer_id"), entitlements, rules.get("expired_entitlement_counts_as_owned", False))
    by_id = {p.get("product_id"): p for p in products}; out=[]
    for source_id in owned:
        source = by_id.get(source_id)
        if not source: continue
        for src, target in _configured_pairs(rules.get("cross_sell_rules", {}), products):
            if src.get("product_id") != source_id or target.get("product_id") in owned: continue
            if not check_product_compatibility(_product_name(src), _product_name(target), rules): continue
            ok, reason = check_customer_eligibility(customer, rules)
            if ok: out.append((target, f"Complements existing {_product_name(src)}", f"{_product_name(src)} -> {_product_name(target)}"))
    return out

def generate_upsell_recommendations(customer, products, entitlements, rules):
    owned = get_customer_products(customer.get("customer_id"), entitlements, rules.get("expired_entitlement_counts_as_owned", False)); by_id={p.get("product_id"):p for p in products}; out=[]
    for src, dst in _configured_pairs(rules.get("upgrade_relationships", {}), products):
        if src.get("product_id") in owned and dst.get("product_id") not in owned:
            ok, _ = check_customer_eligibility(customer, rules)
            if ok: out.append((dst, f"Higher tier upgrade from {_product_name(src)}", f"{_product_name(src)} -> {_product_name(dst)}"))
    return out

def calculate_recommendation_score(matching_score, recommendation_type, rules, history_score=0):
    w=rules.get("weights", {}); rule=100 if recommendation_type in {"Cross-Sell", "Upsell"} else 0
    raw=w.get("rule_relevance",.35)*rule + w.get("profile_similarity",.30)*matching_score + w.get("purchase_history",.20)*history_score + w.get("gap_relevance",.15)*100
    return round(max(0,min(100,raw)),2)

def rank_recommendations(items): return sorted(items, key=lambda x: (-x["matching_score"], -x["recommendation_score"], x["recommended_product"]))

def generate_opportunity_recommendations(customer, products, entitlements, transactions, matches, rules):
    eligible, why=check_customer_eligibility(customer, rules)
    if not eligible: return []
    result=[]; owned=get_customer_products(customer.get("customer_id"), entitlements, rules.get("expired_entitlement_counts_as_owned",False)); names=[_product_name(p) for p in products if p.get("product_id") in owned]
    recs=generate_cross_sell_recommendations(customer,products,entitlements,rules)+generate_upsell_recommendations(customer,products,entitlements,rules)
    seen=set()
    for p, reason, rule in recs:
        pid=p.get("product_id")
        if pid in seen: continue
        seen.add(pid); typ="Upsell" if rule in {f"{_product_name(a)} -> {_product_name(b)}" for a,b in _configured_pairs(rules.get("upgrade_relationships",{}),products)} else "Cross-Sell"
        ms=matches.get(customer.get("customer_id"),{}).get(pid,0); score=calculate_recommendation_score(ms,typ,rules)
        oid=hashlib.sha256(f"{customer.get('customer_id')}|{pid}|{typ}".encode()).hexdigest()[:16]
        result.append({"opportunity_id":oid,"customer_id":customer.get("customer_id",""),"customer_name":customer.get("customer_name") or customer.get("name",""),"current_products":"; ".join(names),"recommended_product":pid,"recommendation_type":typ,"recommendation_reason":reason,"matching_rule":rule,"matching_score":ms,"recommendation_score":score,"eligibility_status":"Eligible"})
    return rank_recommendations(result)

def generate_recommendations_for_all_customers(datasets, rules):
    customers, products, entitlements, transactions=(datasets[k] for k in ("customers","products","entitlements","transactions"))
    matches=match_products_to_customers(customers,products,entitlements,transactions); out=[]
    for c in customers: out.extend(generate_opportunity_recommendations(c,products,entitlements,transactions,matches,rules))
    return rank_recommendations(out)

def main(data_dir="data", output_dir=".", rules_path="rule_config.json"):
    datasets, report=load_datasets(data_dir); rules=load_rules(rules_path); recommendations=generate_recommendations_for_all_customers(datasets,rules); out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
    fields=["opportunity_id","customer_id","customer_name","current_products","recommended_product","recommendation_type","recommendation_reason","matching_rule","matching_score","eligibility_status","recommendation_score"]
    with (out/"recommendations.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(recommendations)
    summary={"total_recommendations":len(recommendations),"cross_sell_count":sum(r["recommendation_type"]=="Cross-Sell" for r in recommendations),"upsell_count":sum(r["recommendation_type"]=="Upsell" for r in recommendations),"high_matching_score_recommendations":sum(r["matching_score"]>=rules["high_matching_score_threshold"] for r in recommendations),"customer_wise_recommendations":{c.get("customer_id",""):[r for r in recommendations if r["customer_id"]==c.get("customer_id")] for c in datasets["customers"]},"validation_report":report,"matching_model":"cosine similarity baseline; relevance score is not purchase probability"}
    (out/"recommendation_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    (out/"data_validation_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return recommendations,summary

if __name__ == "__main__":
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument("--data-dir",default="data"); ap.add_argument("--output-dir",default="."); ap.add_argument("--rules",default="rule_config.json"); a=ap.parse_args(); main(a.data_dir,a.output_dir,a.rules)
