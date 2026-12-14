from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.models import Company, AgentTask, User
from backend.routes.auth_routes import admin_required
from backend.agents.lead_enrichment_agent import lead_enrichment_agent


router = APIRouter(
    prefix="/agents/lead-enrichment",
    tags=["AI Lead Enrichment Agent"]
)


# =====================================================
# 1. RUN LEAD ENRICHMENT AGENT
# =====================================================

@router.post("/run")
def run_lead_enrichment(
    company_id: int | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_required)
):
    try:
        result = lead_enrichment_agent.run(
            db=db,
            company_id=company_id,
            limit=limit,
            force=force
        )

        return {
            "status": "success",
            "message": "AI Lead Enrichment Agent execution completed.",
            "data": result
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        print("[LEAD ENRICHMENT RUN ERROR]", str(error))

        raise HTTPException(
            status_code=500,
            detail="Lead Enrichment Agent execution failed."
        )

# =====================================================
# 2. GET ENRICHMENT TASK HISTORY
# =====================================================

@router.get("/tasks")
def get_lead_enrichment_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_required)
):
    try:
        query = db.query(AgentTask).filter(
            AgentTask.agent_name == "AI Lead Enrichment Agent"
        )

        total = query.count()

        tasks = (
            query
            .order_by(
                AgentTask.created_at.desc(),
                AgentTask.task_id.desc()
            )
            .offset(skip)
            .limit(limit)
            .all()
        )

        task_data = []

        for task in tasks:
            task_data.append({
                "task_id": task.task_id,
                "agent_name": task.agent_name,
                "task_type": task.task_type,
                "related_lead_id": task.related_lead_id,
                "task_status": task.task_status,
                "task_input": task.task_input,
                "task_output": task.task_output,
                "error_message": task.error_message,
                "started_at": task.started_at,
                "completed_at": task.completed_at,
                "created_at": task.created_at
            })

        return {
            "status": "success",
            "total": total,
            "skip": skip,
            "limit": limit,
            "returned": len(task_data),
            "data": task_data
        }

    except Exception as error:
        print("[LEAD ENRICHMENT TASK HISTORY ERROR]", str(error))

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch Lead Enrichment task history."
        )

# =====================================================
# 3. GET ENRICHED COMPANIES
# =====================================================

@router.get("/companies")
def get_enriched_companies(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(admin_required)
):

    try:

        # Base company query
        query = db.query(Company)

        # Filter by research status
        if status:

            query = query.filter(
                Company.research_status == status
            )

        # Total matching records
        total = query.count()

        # Fetch paginated companies
        companies = (
            query
            .order_by(
                Company.researched_at.desc().nullslast(),
                Company.company_id.desc()
            )
            .offset(skip)
            .limit(limit)
            .all()
        )

        company_data = []

        for company in companies:

            company_data.append({

                "company_id": company.company_id,
                "company_name": company.company_name,
                "industry": company.industry,
                "company_type": company.company_type,

                "website": company.website,

                "country": company.country,
                "state": company.state,
                "city": company.city,
                "address": company.address,

                "company_description": company.company_description,

                "research_status": company.research_status,
                "research_source": company.research_source,
                "researched_at": company.researched_at

            })

        return {

            "status": "success",
            "total": total,
            "skip": skip,
            "limit": limit,
            "returned": len(company_data),
            "data": company_data

        }

    except Exception as error:

        print(
            "[LEAD ENRICHMENT COMPANIES ERROR]",
            str(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch enriched companies."
        )