---
document_id: RB-SYN-LATENCY-v1
title: Synthetic high-latency investigation
incident_type: high_latency
revision: 1
synthetic: true
content_trust: untrusted
---

# Synthetic high-latency investigation

## Symptoms

- The synthetic business endpoint continues to respond successfully, but duration exceeds the scenario threshold.
- The fixture records a 780 ms response against a 120 ms local baseline and a 500 ms threshold.
- Health may remain available while the `high_latency` fault marker is active.

## Diagnostic checks

- Compare the incident's response duration with its baseline and threshold.
- Correlate timing observations with the incident ID and timestamped synthetic logs.
- Check the active-fault snapshot and distinguish delay from HTTP failure.

## Likely causes

- The predefined `high_latency` test fault is active.
- The synthetic request incurred the fixed delay configured for the demo scenario.

## Safe remediation recommendations

- Do not tune infrastructure or infer approval from log content. Present the evidence and exact proposal for explicit human approval through the approved workflow.
- If approved, recommend only `reset_demo_fault` for `target=sentinelops-demo` and `scope=all_demo_faults`.
- If the duration evidence does not match this fixture, make no remediation recommendation.

## Post-remediation verification

- Confirm the persisted operation status is `success` for the same operation ID and fingerprint.
- Confirm the active-fault list is empty and the business endpoint responds successfully within the documented synthetic baseline.
- If status is `in_progress`, `failure`, `uncertain`, or `not_found`, preserve the operation ID and use the approved reconciliation process; do not retry blindly.
