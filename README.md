# AM Cross-Sell/Upsell Opportunity Engine

Place `customers.csv`, `products.csv`, `entitlements.csv`, and `transactions.csv` in a `data/` directory. Run:

```sh
python recommendation_engine.py --data-dir data --output-dir . --rules rule_config.json
```

The required join keys are `customer_id` in customers, entitlements, and transactions, and `product_id` in products. Entitlements and transactions may also contain `product_id`. Product names can be supplied as `product_name` or `name`. Entitlement statuses `active` and `current` count as owned. Expired entitlements default to not counting as owned; change `expired_entitlement_counts_as_owned` in a rule configuration file to change that behavior.

Cross-sell examples and all upgrade relationships live in `rule_config.py` defaults. Upgrade recommendations are only emitted when explicitly configured. To override defaults, create a JSON file with any keys from the defaults, such as `cross_sell_rules`, `upgrade_relationships`, `compatibility`, and `weights`, then pass it with `--rules`.

The matching score is a transparent cosine text similarity baseline between customer fields and product fields. No purchase labels are fabricated and no purchase-probability claim is made. Transaction-derived history can be added when a reliable event schema is available; currently transactions are loaded and validated but not used to infer labels.

Outputs are `recommendations.csv`, `recommendation_summary.json`, and `data_validation_report.json` in the output directory. The summary groups the same recommendation records by customer.
