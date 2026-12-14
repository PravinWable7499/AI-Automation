
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.routes.auth_routes import admin_required
from backend.models.models import AgentTask, Company, User
from backend.agents.buyer_discovery_agent import buyer_discovery_agent


router = APIRouter(
    prefix="/agents/buyer-discovery",
    tags=["Buyer Discovery Agent"]
)


# =====================================================
# BUYER DISCOVERY REQUEST SCHEMA
# =====================================================

class BuyerDiscoveryRequest(BaseModel):

    location: str = Field(
        min_length=2,
        max_length=150
    )

    radius_km: int = Field(
        default=10,
        ge=1,
        le=50
    )


# =====================================================
# 1. RUN BUYER DISCOVERY AGENT
# =====================================================

@router.post("/run")
def run_buyer_discovery(
    request: BuyerDiscoveryRequest,
    db: Session = Depends(get_db),
    _: User = Depends(admin_required)
):

    task = AgentTask(
        agent_name="Buyer Discovery Agent",
        task_type="Company Discovery",
        task_input={
            "location": request.location,
            "radius_km": request.radius_km
        },
        task_status="Running"
    )

    try:

        db.add(task)
        db.commit()
        db.refresh(task)

        task_id = task.task_id

        result = buyer_discovery_agent.run(
            db=db,
            location=request.location.strip(),
            radius_km=request.radius_km
        )

        task.task_output = result
        task.task_status = "Completed"
        task.completed_at = datetime.now(timezone.utc)

        db.commit()

        return {
            "status": "success",
            "task_id": task_id,
            "message": "Buyer Discovery Agent execution completed.",
            "data": result
        }

    except Exception as error:

        print("[BUYER DISCOVERY RUN ERROR]", str(error))

        db.rollback()

        task_id = getattr(task, "task_id", None)

        if task_id is not None:

            try:

                failed_task = db.get(AgentTask, task_id)

                if failed_task:

                    failed_task.task_status = "Failed"
                    failed_task.error_message = str(error)
                    failed_task.completed_at = datetime.now(timezone.utc)

                    db.commit()

            except Exception as db_error:

                print(
                    "[BUYER DISCOVERY TASK UPDATE ERROR]",
                    str(db_error)
                )

                db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Buyer Discovery Agent execution failed."
        )


# =====================================================
# 2. GET ALL DISCOVERED COMPANIES
# =====================================================

@router.get("/companies")
def get_discovered_companies(
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=150
    ),
    skip: int = Query(
        default=0,
        ge=0
    ),
    limit: int = Query(
        default=100,
        ge=1,
        le=500
    ),
    db: Session = Depends(get_db),
    _: User = Depends(admin_required)
):

    try:

        query = db.query(Company)

        # Optional company search
        if search and search.strip():

            search_term = f"%{search.strip()}%"

            query = query.filter(
                or_(
                    Company.company_name.ilike(search_term),
                    Company.industry.ilike(search_term),
                    Company.company_type.ilike(search_term),
                    Company.city.ilike(search_term)
                )
            )

        # Total matching companies
        total_companies = query.count()

        # Fetch companies with pagination
        companies = (
            query
            .order_by(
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
                "business_type": company.company_type,
                "website": company.website,

                "country": company.country,
                "state": company.state,
                "city": company.city,
                "address": company.address,

                "source": company.source,

                "potential": company.potential_level,
                "score": company.potential_score,
                "potential_reason": company.potential_reason,

                "research_status": company.research_status

            })

        return {
            "status": "success",
            "total_companies": total_companies,
            "returned_companies": len(company_data),
            "skip": skip,
            "limit": limit,
            "data": company_data
        }

    except Exception as error:

        print(
            "[BUYER DISCOVERY COMPANIES ERROR]",
            str(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch discovered companies."
        )
