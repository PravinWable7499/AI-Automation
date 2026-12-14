
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, Date, DateTime,
    ForeignKey, Numeric, JSON, UniqueConstraint, Index
)
from sqlalchemy.sql import func

from backend.database import Base


# =====================================================
# 1. USERS
# =====================================================

class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="Employee")
    designation = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 2. PRODUCTS
# =====================================================

class Product(Base):
    __tablename__ = "products"

    product_id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String(150), nullable=False)
    product_category = Column(String(100))
    grade = Column(String(100))
    diameter = Column(String(100))
    specifications = Column(Text)
    description = Column(Text)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())



# =====================================================
# 3. COMPANIES
# =====================================================

class Company(Base):
    __tablename__ = "companies"

    company_id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(200), nullable=False)
    industry = Column(String(150))
    company_type = Column(String(100))
    website = Column(String(255))
    country = Column(String(100))
    state = Column(String(100))
    city = Column(String(100))
    address = Column(Text)
    source = Column(String(150))
    company_description = Column(Text)

    # Company Business Information
    employee_count = Column(Integer)
    annual_turnover = Column(Numeric(18, 2))
    turnover_currency = Column(String(10), default="INR")
    turnover_year = Column(Integer)
    company_size = Column(String(50))

    # AI Company Potential Analysis
    potential_level = Column(String(30))
    potential_score = Column(Numeric(5, 2))
    potential_reason = Column(Text)
    potential_confidence = Column(Numeric(5, 2))

    # Research Information
    research_status = Column(String(50), default="Pending")
    research_source = Column(Text)
    researched_at = Column(DateTime(timezone=True))

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


# =====================================================
# 4. CONTACTS
# =====================================================

class Contact(Base):
    __tablename__ = "contacts"

    contact_id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.company_id"), nullable=False)
    contact_name = Column(String(150))
    designation = Column(String(150))
    email = Column(String(150))
    mobile = Column(String(30))
    country_code = Column(String(10))
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 5. LEADS
# =====================================================

class Lead(Base):
    __tablename__ = "leads"

    lead_id = Column(Integer, primary_key=True, index=True)
    company_id = Column(Integer, ForeignKey("companies.company_id"), nullable=False)
    contact_id = Column(Integer, ForeignKey("contacts.contact_id"))
    product_id = Column(Integer, ForeignKey("products.product_id"))

    lead_source = Column(String(150))
    lead_status = Column(String(100), default="New Lead")
    priority = Column(String(30), default="Medium")
    estimated_quantity = Column(Numeric(15, 2))
    quantity_unit = Column(String(30))
    expected_value = Column(Numeric(15, 2))
    assigned_to = Column(Integer, ForeignKey("users.user_id"))

    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


# =====================================================
# 6. LEAD ACTIVITIES
# =====================================================

class LeadActivity(Base):
    __tablename__ = "lead_activities"

    activity_id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.lead_id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.user_id"))
    activity_type = Column(String(100))
    description = Column(Text)
    activity_date = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 7. CAMPAIGNS
# =====================================================

class Campaign(Base):
    __tablename__ = "campaigns"

    campaign_id = Column(Integer, primary_key=True, index=True)
    campaign_name = Column(String(200), nullable=False)
    campaign_type = Column(String(50), nullable=False)
    subject = Column(String(255))
    message_template = Column(Text)
    status = Column(String(50), default="Draft")
    created_by = Column(Integer, ForeignKey("users.user_id"))
    scheduled_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 8. MESSAGES
# =====================================================

class Message(Base):
    __tablename__ = "messages"

    message_id = Column(Integer, primary_key=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.campaign_id"))
    lead_id = Column(Integer, ForeignKey("leads.lead_id"))
    contact_id = Column(Integer, ForeignKey("contacts.contact_id"))

    channel = Column(String(50))
    recipient = Column(String(200))
    subject = Column(String(255))
    message_body = Column(Text)
    status = Column(String(50), default="Pending")
    provider_message_id = Column(String(255))
    sent_at = Column(DateTime(timezone=True))
    delivered_at = Column(DateTime(timezone=True))
    replied_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 9. FOLLOWUPS
# =====================================================

class Followup(Base):
    __tablename__ = "followups"

    followup_id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.lead_id"), nullable=False)
    contact_id = Column(Integer, ForeignKey("contacts.contact_id"))
    channel = Column(String(50))
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(50), default="Pending")
    followup_message = Column(Text)
    completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 10. CALLS
# =====================================================

class Call(Base):
    __tablename__ = "calls"

    call_id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.lead_id"), nullable=False)
    contact_id = Column(Integer, ForeignKey("contacts.contact_id"))

    phone_number = Column(String(30))
    language = Column(String(50))
    provider_call_id = Column(String(255))
    call_status = Column(String(50))
    duration_seconds = Column(Integer)
    call_summary = Column(Text)
    extracted_requirements = Column(JSON)
    recording_url = Column(Text)
    next_followup_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 11. QUOTATIONS
# =====================================================

class Quotation(Base):
    __tablename__ = "quotations"

    quotation_id = Column(Integer, primary_key=True, index=True)
    quotation_number = Column(String(100), unique=True, nullable=False)
    lead_id = Column(Integer, ForeignKey("leads.lead_id"), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.company_id"), nullable=False)

    quotation_date = Column(Date, server_default=func.current_date())
    valid_until = Column(Date)
    subtotal = Column(Numeric(15, 2), default=0)
    tax_amount = Column(Numeric(15, 2), default=0)
    freight_amount = Column(Numeric(15, 2), default=0)
    total_amount = Column(Numeric(15, 2), default=0)

    payment_terms = Column(Text)
    delivery_terms = Column(Text)
    status = Column(String(50), default="Draft")
    pdf_path = Column(Text)
    created_by = Column(Integer, ForeignKey("users.user_id"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 12. QUOTATION ITEMS
# =====================================================

class QuotationItem(Base):
    __tablename__ = "quotation_items"

    item_id = Column(Integer, primary_key=True, index=True)
    quotation_id = Column(
        Integer, ForeignKey("quotations.quotation_id"), nullable=False
    )
    product_id = Column(Integer, ForeignKey("products.product_id"), nullable=False)

    grade = Column(String(100))
    diameter = Column(String(100))
    quantity = Column(Numeric(15, 2), nullable=False)
    unit = Column(String(30))
    rate = Column(Numeric(15, 2), nullable=False)
    amount = Column(Numeric(15, 2), nullable=False)


# =====================================================
# 13. QUOTATION APPROVALS
# =====================================================

class QuotationApproval(Base):
    __tablename__ = "quotation_approvals"

    approval_id = Column(Integer, primary_key=True, index=True)
    quotation_id = Column(
        Integer, ForeignKey("quotations.quotation_id"), nullable=False
    )
    requested_by = Column(Integer, ForeignKey("users.user_id"))
    approved_by = Column(Integer, ForeignKey("users.user_id"))

    approval_status = Column(String(50), default="Pending")
    comments = Column(Text)
    requested_at = Column(DateTime(timezone=True), server_default=func.now())
    approved_at = Column(DateTime(timezone=True))


# =====================================================
# 14. DEALS
# =====================================================

class Deal(Base):
    __tablename__ = "deals"

    deal_id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.lead_id"), nullable=False)
    quotation_id = Column(Integer, ForeignKey("quotations.quotation_id"))

    deal_name = Column(String(200))
    deal_stage = Column(String(100), default="Negotiation")
    deal_value = Column(Numeric(15, 2))
    probability = Column(Numeric(5, 2))
    expected_closing_date = Column(Date)
    assigned_to = Column(Integer, ForeignKey("users.user_id"))
    lost_reason = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 15. PURCHASE ORDERS
# =====================================================

class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    purchase_order_id = Column(Integer, primary_key=True, index=True)
    deal_id = Column(Integer, ForeignKey("deals.deal_id"), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.company_id"), nullable=False)

    po_number = Column(String(150), nullable=False)
    po_date = Column(Date)
    po_amount = Column(Numeric(15, 2))
    delivery_date = Column(Date)
    document_path = Column(Text)
    status = Column(String(50), default="Received")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("company_id", "po_number", name="uq_company_po_number"),
    )


# =====================================================
# 16. AGENT TASKS
# =====================================================

class AgentTask(Base):
    __tablename__ = "agent_tasks"

    task_id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String(150), nullable=False)
    task_type = Column(String(150))
    related_lead_id = Column(Integer, ForeignKey("leads.lead_id"))

    task_input = Column(JSON)
    task_output = Column(JSON)
    task_status = Column(String(50), default="Pending")
    error_message = Column(Text)

    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# =====================================================
# 17. AUDIT LOGS
# =====================================================

class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id"))
    action = Column(String(150), nullable=False)
    table_name = Column(String(100))
    record_id = Column(Integer)
    old_values = Column(JSON)
    new_values = Column(JSON)
    ip_address = Column(String(50))
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# Useful indexes
Index("ix_leads_status_priority", Lead.lead_status, Lead.priority)
Index("ix_followups_status_scheduled", Followup.status, Followup.scheduled_at)
Index("ix_messages_status", Message.status)
Index("ix_agent_tasks_status", AgentTask.task_status)
