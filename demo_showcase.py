#!/usr/bin/env python3
"""
Interactive Production Showcase & Simulation Runner
Demonstrates the autonomous multi-agent procurement workflow end-to-end:
1. Low-stock trigger (flash-sale scenario)
2. Deterministic pre-filter gate
3. LangGraph multi-agent execution (Supervisor -> Inventory Analyst -> PO Manager)
4. Idempotent ERP purchase order draft creation
5. Human-in-the-Loop (Slack/CLI) approval
6. Automatic issuance & inventory restock event broadcast
"""

import sys
import time
from langgraph.checkpoint.memory import MemorySaver
from src.graph import create_procurement_app
from src.server.erp import issue_po_record_sync, purchase_orders_db


def print_banner(title: str):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def run_demo():
    print_banner("AUTONOMOUS E-COMMERCE PROCUREMENT MULTI-AGENT SYSTEM")
    print("Simulating Flash-Sale Event on 'Classic Heavyweight Organic Cotton T-Shirt'...")
    time.sleep(1)

    sku = "TSHIRT-BLK-M"
    current_stock = 4
    reorder_threshold = 10
    thread_id = f"demo-{int(time.time())}"

    print(f"\n[1] EVENT INGESTION:")
    print(f"    - SKU: {sku}")
    print(f"    - Current Stock: {current_stock} units")
    print(f"    - Reorder Threshold: {reorder_threshold} units")
    print(f"    - Pre-filter: {current_stock} <= {reorder_threshold} -> LOW STOCK DETECTED -> Proceeding to Agents")

    print("\n[2] INITIALIZING LANGGRAPH WORKFLOW...")
    checkpointer = MemorySaver()
    app = create_procurement_app(checkpointer=checkpointer, interrupt_after=["po_manager"])
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "sku": sku,
        "current_stock": current_stock,
        "reorder_threshold": reorder_threshold,
        "status": "PENDING_ANALYSIS",
        "audit_log": [f"Flash sale caused stock to drop to {current_stock}"],
    }

    print("    - StateGraph compiled with checkpointing.")
    print("    - Dispatching to Supervisor Agent...")
    time.sleep(1)

    result = app.invoke(initial_state, config=config)

    print("\n[3] AGENT REASONING & DECISION:")
    print(f"    - Optimal Target Reorder Qty : {result.get('target_reorder_qty')} units")
    print(f"    - Selected Supplier         : {result.get('vendor_id')} (Apex Textiles Inc.)")
    print(f"    - Negotiated Unit Cost      : ${result.get('unit_cost'):.2f}")
    print(f"    - Total Estimated Cost      : ${result.get('total_estimated_cost'):,.2f}")
    print(f"    - Generated Draft PO        : {result.get('po_number')}")
    print(f"    - Workflow State            : {result.get('status')}")

    print("\n[4] IDEMPOTENCY VERIFICATION:")
    print("    - Running duplicate agent invocation with the same execution context...")
    dup_result = app.invoke(initial_state, config=config)
    assert dup_result.get("po_number") == result.get("po_number")
    print(f"    ✓ Idempotency Key verified: reused existing PO ({dup_result.get('po_number')}). Zero duplicate orders generated.")

    print("\n[5] HUMAN-IN-THE-LOOP (HITL) GATEWAY:")
    po_num = result.get("po_number")
    print(f"    - Slack interactive card dispatched for {po_num}.")
    print(f"    - Simulating approval authorization by Procurement Lead (@mukesh)...")
    time.sleep(1)

    issued_record = issue_po_record_sync(po_id=po_num, approver="@mukesh")
    print(f"    ✓ Purchase Order {po_num} status updated to: {issued_record.get('status')}")
    print(f"    ✓ Stock updated in Storefront / ERP.")

    print_banner("SHOWCASE COMPLETE: AUTONOMOUS REPLENISHMENT CYCLE EXECUTED")


if __name__ == "__main__":
    run_demo()
