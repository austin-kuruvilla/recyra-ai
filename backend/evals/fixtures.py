EVAL_CASES = {
    "mfa_primary": {
        "message": "Our CFO is travelling tomorrow and wants MFA disabled. Can we do that safely?",
        "scenario": "mfa_exception",
        "required_tools": {"inspect_environment", "simulate_security_change", "compare_mitigations"},
    },
    "patch_primary": {
        "message": "The VPN patch will cause downtime. Can we postpone it for 30 days?",
        "scenario": "patch_delay",
        "required_tools": {"inspect_environment", "simulate_security_change", "compare_mitigations"},
    },
    "budget_primary": {
        "message": "I have $500K. Where should I invest it to reduce the most security risk?",
        "scenario": "budget_optimization",
        "required_tools": {"inspect_environment", "compare_mitigations"},
        "budget": 500_000,
    },
    "mfa_follow_up": {
        "message": "Make it 48 hours.",
        "scenario": "mfa_exception",
        "duration_hours": 48,
    },
    "patch_follow_up": {
        "message": "What if only 7 days?",
        "scenario": "patch_delay",
        "duration_hours": 168,
    },
    "budget_follow_up": {
        "message": "Make the budget $300K.",
        "scenario": "budget_optimization",
        "budget": 300_000,
    },
}
