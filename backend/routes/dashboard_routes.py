from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.database import get_db
from backend.models.models import (
    Company,
    Lead,
    Message,
    Call,
    Quotation,
    Deal,
    AgentTask
)
from backend.routes.auth_routes import admin_required
from backend.models.models import User


router = APIRouter(
    prefix="/dashboard",
    tags=["Admin Dashboard"]
)


@router.get("/stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_required)
):

    # 1. Total companies
    total_companies = db.query(
        func.count(Company.company_id)
    ).scalar() or 0

    # 2. Qualified leads
    total_qualified_leads = db.query(
        func.count(Lead.lead_id)
    ).filter(
        Lead.lead_status.ilike("%qualified%")
    ).scalar() or 0

    # 3. Interested buyers
    interested_buyers = db.query(
        func.count(Lead.lead_id)
    ).filter(
        Lead.lead_status.ilike("%interested%")
    ).scalar() or 0

    # 4. Emails sent
    emails_sent = db.query(
        func.count(Message.message_id)
    ).filter(
        Message.channel.ilike("%email%"),
        Message.sent_at.isnot(None)
    ).scalar() or 0

    # 5. WhatsApp messages sent
    whatsapp_sent = db.query(
        func.count(Message.message_id)
    ).filter(
        Message.channel.ilike("%whatsapp%"),
        Message.sent_at.isnot(None)
    ).scalar() or 0

    # 6. Buyer response rate
    total_messages = db.query(
        func.count(Message.message_id)
    ).filter(
        Message.sent_at.isnot(None)
    ).scalar() or 0

    replied_messages = db.query(
        func.count(Message.message_id)
    ).filter(
        Message.replied_at.isnot(None)
    ).scalar() or 0

    response_rate = (
        round((replied_messages / total_messages) * 100, 2)
        if total_messages > 0 else 0
    )

    # 7. Completed AI calls
    calls_completed = db.query(
        func.count(Call.call_id)
    ).filter(
        Call.call_status.ilike("%completed%")
    ).scalar() or 0

    # 8. Total quotations
    quotations_generated = db.query(
        func.count(Quotation.quotation_id)
    ).scalar() or 0

    # 9. Quotations awaiting approval
    quotations_pending = db.query(
        func.count(Quotation.quotation_id)
    ).filter(
        Quotation.status.ilike("%pending%")
    ).scalar() or 0

    # 10. Deals in negotiation
    deals_in_negotiation = db.query(
        func.count(Deal.deal_id)
    ).filter(
        Deal.deal_stage.ilike("%negotiation%")
    ).scalar() or 0

    # 11. Closed deals
    closed_deals = db.query(
        func.count(Deal.deal_id)
    ).filter(
        Deal.deal_stage.ilike("%closed%")
    ).scalar() or 0

    # 12. Expected sales revenue
    expected_revenue = db.query(
        func.coalesce(func.sum(Deal.deal_value), 0)
    ).scalar() or 0

    # 13. Agent task summary
    total_agent_tasks = db.query(
        func.count(AgentTask.task_id)
    ).scalar() or 0

    completed_tasks = db.query(
        func.count(AgentTask.task_id)
    ).filter(
        AgentTask.task_status.ilike("%completed%")
    ).scalar() or 0

    running_tasks = db.query(
        func.count(AgentTask.task_id)
    ).filter(
        AgentTask.task_status.ilike("%running%")
    ).scalar() or 0

    failed_tasks = db.query(
        func.count(AgentTask.task_id)
    ).filter(
        AgentTask.task_status.ilike("%failed%")
    ).scalar() or 0

    return {
        "status": "success",
        "data": {
            "total_companies": total_companies,
            "total_qualified_leads": total_qualified_leads,
            "interested_buyers": interested_buyers,
            "emails_sent": emails_sent,
            "whatsapp_sent": whatsapp_sent,
            "response_rate": response_rate,
            "calls_completed": calls_completed,
            "quotations_generated": quotations_generated,
            "quotations_pending": quotations_pending,
            "deals_in_negotiation": deals_in_negotiation,
            "closed_deals": closed_deals,
            "expected_revenue": float(expected_revenue),
            "agent_tasks": {
                "total": total_agent_tasks,
                "completed": completed_tasks,
                "running": running_tasks,
                "failed": failed_tasks
            }
        }
    }