"""
Automated Evaluation Suite for Autonomous Multi-Agent Procurement System.
Benchmarks decision accuracy, trajectory compliance, safety constraints, and idempotency.
"""

import pytest
from langgraph.checkpoint.memory import MemorySaver
from src.graph import create_procurement_app
from src.server.erp import purchase_orders_db


EVAL_SCENARIOS = [
    {
        "id": "EVAL-01-STANDARD-REPLENISHMENT",
        "description": "Standard stock dip below reorder threshold triggers correct order calculation",
        "initial_state": {
            "sku": "TSHIRT-BLK-M",
            "current_stock": 4,
            "reorder_threshold": 10,
            "status": "PENDING_ANALYSIS",
            "audit_log": ["Ingested via Kafka event"],
        },
        "expected": {
            "status": "AWAITING_APPROVAL",
            "target_reorder_qty": 176,
            "vendor_id": "VEND-102",
            "unit_cost": 8.50,
            "total_estimated_cost": 1496.00,
        },
    },
    {
        "id": "EVAL-02-SAFETY-STOCK-MARGIN",
        "description": "Higher burn rate product maintains safety stock threshold",
        "initial_state": {
            "sku": "SKU-WIDGET-01",
            "current_stock": 10,
            "reorder_threshold": 25,
            "status": "PENDING_ANALYSIS",
            "audit_log": ["Ingested via Kafka event"],
        },
        "expected": {
            "status": "AWAITING_APPROVAL",
            "target_reorder_qty": 175,
            "vendor_id": "VEND-ACME-001",
            "total_estimated_cost": 2187.50,
        },
    },
]


@pytest.mark.parametrize("scenario", EVAL_SCENARIOS, ids=[s["id"] for s in EVAL_SCENARIOS])
def test_agent_decision_accuracy(scenario):
    """Verify that multi-agent graph converges to expected optimal procurement decision."""
    app = create_procurement_app(checkpointer=MemorySaver(), interrupt_after=["po_manager"])
    config = {"configurable": {"thread_id": f"eval-{scenario['id']}"}}

    result = app.invoke(scenario["initial_state"], config=config)
    expected = scenario["expected"]

    for field, expected_val in expected.items():
        assert result.get(field) == expected_val, (
            f"Eval failure in {scenario['id']} on field '{field}': "
            f"expected {expected_val}, got {result.get(field)}"
        )


def test_agent_idempotency_prevents_duplicate_orders():
    """Verify that invoking the workflow repeatedly with identical thread produces the exact same PO."""
    purchase_orders_db.clear()
    app = create_procurement_app(checkpointer=MemorySaver(), interrupt_after=["po_manager"])
    thread_id = "eval-thread-idemp-001"
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "sku": "TSHIRT-BLK-M",
        "current_stock": 2,
        "reorder_threshold": 10,
        "status": "PENDING_ANALYSIS",
        "audit_log": ["Run 1"],
    }

    first_run = app.invoke(initial_state, config=config)
    first_po = first_run.get("po_number")
    assert first_po is not None

    # Secondary execution with same thread & SKU
    second_run = app.invoke(initial_state, config=config)
    second_po = second_run.get("po_number")

    assert first_po == second_po, f"Idempotency violation: generated {second_po} instead of reusing {first_po}"
