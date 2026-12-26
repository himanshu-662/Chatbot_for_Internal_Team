import os
import sys
import shutil
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    HRFlowable,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

# Reconfigure stdout to use UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

NAVY = colors.HexColor("#14253D")
COPPER = colors.HexColor("#B84426")
SLATE = colors.HexColor("#525B66")
PAPER = colors.HexColor("#F5F2EB")
RULE = colors.HexColor("#D5CFC4")
WHITE = colors.white


def _build_styles():
    styles = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "DocTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=23,
            spaceAfter=4,
            textColor=NAVY,
        ),
        "subtitle": ParagraphStyle(
            "DocSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            spaceAfter=10,
            textColor=COPPER,
        ),
        "h2": ParagraphStyle(
            "SectionH2",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=16,
            spaceBefore=12,
            spaceAfter=6,
            textColor=NAVY,
        ),
        "body": ParagraphStyle(
            "DocBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9.8,
            leading=14.2,
            spaceAfter=8,
            textColor=colors.HexColor("#1F2933"),
        ),
        "bullet": ParagraphStyle(
            "DocBullet",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.8,
            leftIndent=14,
            spaceAfter=5,
            textColor=colors.HexColor("#1F2933"),
        ),
        "meta": ParagraphStyle(
            "DocMeta",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=SLATE,
        ),
    }


def _make_table(rows, col_widths=None):
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
                ("TOPPADDING", (0, 0), (-1, 0), 7),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PAPER]),
                ("GRID", (0, 0), (-1, -1), 0.5, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 1), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return tbl


def create_multipage_pdf(filename, title, access_level, doc_id, owner, pages_content):
    """Generates a polished, structured PDF with at least 3 pages of context."""
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    styles = _build_styles()

    def _draw_chrome(canvas, doc):
        canvas.saveState()
        w, h = letter
        # Top hairline bar
        canvas.setStrokeColor(NAVY)
        canvas.setLineWidth(1.5)
        canvas.line(54, h - 34, w - 54, h - 34)
        canvas.setFont("Helvetica-Bold", 7.5)
        canvas.setFillColor(SLATE)
        canvas.drawString(54, h - 28, f"DMS SOLUTIONS  |  {doc_id}")
        canvas.setFillColor(COPPER)
        canvas.drawRightString(w - 54, h - 28, f"CLEARANCE: {access_level.upper()}")

        # Footer hairline bar
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.75)
        canvas.line(54, 38, w - 54, 38)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(SLATE)
        canvas.drawString(54, 26, f"Owner: {owner}  •  Effective FY 2026  •  Version 2.4")
        canvas.drawRightString(w - 54, 26, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=54,
        bottomMargin=54,
        title=title,
    )

    story = [
        Paragraph(title, styles["title"]),
        Paragraph(
            f"DOCUMENT ID: {doc_id} &nbsp;|&nbsp; ACCESS LEVEL: {access_level.upper()} &nbsp;|&nbsp; EFFECTIVE: FY 2026",
            styles["subtitle"],
        ),
        HRFlowable(width="100%", thickness=1, color=RULE, spaceAfter=10),
    ]

    for page_idx, elements in enumerate(pages_content):
        if page_idx > 0:
            story.append(PageBreak())
        for kind, payload in elements:
            if kind == "h2":
                story.append(Paragraph(payload, styles["h2"]))
            elif kind == "p":
                story.append(Paragraph(payload, styles["body"]))
            elif kind == "b":
                story.append(Paragraph(f"&bull; {payload}", styles["bullet"]))
            elif kind == "table":
                rows, widths = payload
                story.append(Spacer(1, 0.08 * inch))
                story.append(_make_table(rows, col_widths=widths))
                story.append(Spacer(1, 0.14 * inch))
            elif kind == "spacer":
                story.append(Spacer(1, payload * inch))

    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    print(f"Successfully generated ({len(pages_content)} pages): {filename}")


def build_catalog():
    """Returns 14 rich multi-page enterprise documents across 5 RBAC tiers."""
    return {
        # =====================================================================
        # 1. PUBLIC / ALL EMPLOYEES
        # =====================================================================
        "public/company_handbook.pdf": (
            "DMS Solutions Employee Handbook & Office Guidelines",
            "Public / All Employees",
            "DMS-PUB-001",
            "People Operations",
            [
                # Page 1
                [
                    ("h2", "1. Welcome & Organizational Mission"),
                    ("p", "Welcome to DMS Solutions. This handbook outlines our general operational rules, working hours, hybrid workplace expectations, and behavioral standards applicable to all full-time employees, part-time staff, interns, and global contractors."),
                    ("p", "Our mission is to build resilient, security-first enterprise software that helps regulated organizations retrieve and reason over institutional knowledge without compromising data privacy. Every team member is expected to uphold three core operating values: Radical Clarity, Zero-Leakage Stewardship, and Accountable Ownership."),
                    ("h2", "2. Core Working Hours & Collaboration Norms"),
                    ("p", "<b>Core Working Hours:</b> Standard business hours are 9:00 AM to 6:00 PM local office time, Monday through Friday. Core collaboration hours when all team members are expected to be reachable on Slack and available for synchronous discussions are 10:00 AM to 4:00 PM."),
                    ("p", "<b>Hybrid Work Policy:</b> Employees in eligible roles may work remotely up to 2 days per week with manager coordination. Tuesdays and Thursdays are designated as in-office collaboration days to preserve team mentorship, whiteboarding, and cross-functional alignment."),
                    ("p", "<b>Async-First Documentation:</b> Decisions affecting more than one team must be documented in written memos within 24 hours of a meeting. Status updates are posted asynchronously in team channels every Friday before 4:00 PM."),
                    ("h2", "3. Workplace Dress Code & Office Etiquette"),
                    ("p", "<b>Workplace Dress Code:</b> DMS Solutions maintains a Smart Casual dress code. When meeting clients or attending external partner conferences, business casual attire is expected. Office quiet zones (Pods A–D and the 4th-floor library) are strictly reserved for focused work and phone-free reading."),
                    ("b", "Book conference rooms at least 15 minutes ahead and release unused bookings automatically."),
                    ("b", "Keep desks clear of printed confidential material at the end of every business day."),
                    ("b", "Wear your company NFC badge visibly in all lobby, elevator, and restricted engineering zones."),
                ],
                # Page 2
                [
                    ("h2", "4. Official 2026 Holiday Calendar"),
                    ("p", "All regional offices observe official public holidays including New Year's Day (Jan 1), Memorial Day (May 25), Independence Day (Jul 3 observed), Labor Day (Sep 7), Thanksgiving (Nov 26), and Christmas Day (Dec 25). Each employee also receives 2 floating cultural holidays per year."),
                    ("table", (
                        [
                            ["Holiday", "Observed Date (2026)", "Region Coverage", "Floating Eligible"],
                            ["New Year's Day", "Thursday, January 1", "Global", "No"],
                            ["Memorial Day", "Monday, May 25", "North America", "Swap available"],
                            ["Independence Day (Observed)", "Friday, July 3", "United States", "Swap available"],
                            ["Labor Day", "Monday, September 7", "North America", "No"],
                            ["Thanksgiving Day", "Thursday, November 26", "United States", "Swap available"],
                            ["Christmas Day", "Friday, December 25", "Global", "No"],
                            ["Floating Cultural Holidays (2)", "Employee Choice", "Global", "Yes (7-day notice)"],
                        ],
                        [2.0 * inch, 1.7 * inch, 1.5 * inch, 1.3 * inch],
                    )),
                    ("h2", "5. Equipment, Badge Security & Visitor Protocol"),
                    ("p", "Every full-time employee is issued a company-managed laptop with full-disk encryption (FileVault or BitLocker), hardware MFA key (YubiKey 5), and endpoint protection. Personal USB flash drives are disabled across all corporate workstations."),
                    ("b", "Visitors must check in at reception, sign a digital NDA, and remain escorted at all times."),
                    ("b", "Lost or stolen badges must be reported to Workplace Security (security@dmssolutions.internal) within 2 hours."),
                    ("b", "Company laptops may not be used to store unencrypted customer exports or personal cloud backups."),
                ],
                # Page 3
                [
                    ("h2", "6. Onboarding Checklist & First 30 Days"),
                    ("p", "New hires complete structured onboarding milestones during their first month to ensure safe access to systems and cultural fluency."),
                    ("table", (
                        [
                            ["Milestone", "Owner", "Target Window", "Verification Artifact"],
                            ["IT Hardware & MFA Setup", "IT Helpdesk", "Day 1", "Signed asset receipt"],
                            ["Security & RBAC Awareness Training", "InfoSec", "Week 1", "Quiz score >= 90%"],
                            ["Code of Conduct & Handbook Attestation", "People Ops", "Week 1", "Workday acknowledgment"],
                            ["Departmental Buddy Pairing", "Hiring Manager", "Week 2", "Kickoff notes"],
                            ["30-Day Alignment Check-In", "Direct Manager", "Day 30", "Goal tracker entry"],
                        ],
                        [2.1 * inch, 1.3 * inch, 1.2 * inch, 1.9 * inch],
                    )),
                    ("h2", "7. Frequently Asked Questions (FAQ)"),
                    ("p", "<b>Q: Can I request a permanent remote exception?</b><br/>A: Permanent remote exceptions require VP approval and People Ops review based on role requirements, time-zone overlap, and regional tax registration."),
                    ("p", "<b>Q: Who handles ergonomic home office requests?</b><br/>A: Employees may submit a one-time $500 ergonomic setup reimbursement for monitors, chairs, or standing desk converters after passing 30 days of tenure."),
                    ("h2", "8. Document Control & Revision History"),
                    ("p", "Version 2.4 — Updated 2026 holiday schedule and hybrid collaboration guidance. Maintained by People Operations (handbook@dmssolutions.internal). Next scheduled review: January 2027."),
                ],
            ],
        ),
        "public/benefits_overview.pdf": (
            "General Employee Perks and Wellness Benefits",
            "Public / All Employees",
            "DMS-PUB-002",
            "Total Rewards & Benefits",
            [
                [
                    ("h2", "1. Philosophy & Eligibility"),
                    ("p", "DMS Solutions is committed to supporting every employee's health, wellbeing, financial resilience, and work-life balance through our comprehensive benefits program. Full-time employees working 30 or more hours per week are eligible starting on their first day of employment."),
                    ("p", "Benefits enrollment windows open during onboarding (30-day window) and annually every November during Open Enrollment. Qualifying life events (marriage, birth/adoption, relocation, or loss of other coverage) permit mid-year changes within 30 days."),
                    ("h2", "2. Paid Time Off (PTO) & Leave Accrual"),
                    ("p", "<b>Paid Time Off (PTO):</b> All full-time employees accrue 20 days of paid vacation per calendar year, plus standard public holidays. Unused PTO up to 5 days can be rolled over to the following year."),
                    ("p", "<b>Sick & Mental Health Leave:</b> Separate from vacation, employees receive 10 paid sick days per year for personal illness, medical appointments, mental health recovery, or caring for an immediate family member."),
                    ("p", "<b>Parental Leave:</b> Primary and secondary caregivers receive 16 weeks of 100% paid parental leave following the birth, adoption, or foster placement of a child, usable flexibly within the first 12 months."),
                    ("b", "Bereavement Leave: Up to 10 paid days for immediate family loss and 3 days for extended family."),
                    ("b", "Volunteer Time Off (VTO): 2 paid days annually to support accredited nonprofit organizations."),
                ],
                [
                    ("h2", "3. Health, Dental & Vision Coverage Summary"),
                    ("p", "<b>Medical, Dental, and Vision:</b> Comprehensive health insurance coverage is provided to all full-time staff from their first day of employment. The company covers 85% of individual health insurance premiums and 70% of eligible dependent premiums."),
                    ("table", (
                        [
                            ["Benefit Plan", "Employer Share", "Deductible (Single)", "Key Coverage Highlights"],
                            ["PPO Gold Medical", "85%", "$500 / year", "Broad national network, $20 PCP copay"],
                            ["HDHP + HSA Medical", "90%", "$1,600 / year", "$1,000 annual employer HSA contribution"],
                            ["Dental Premier", "85%", "$50 / year", "100% preventive, 80% basic, $2,000 max"],
                            ["Vision Plus", "100%", "$0 exam", "$200 annual frames or contact lens allowance"],
                            ["Life & AD&D", "100%", "N/A", "2x annual base salary coverage baseline"],
                        ],
                        [1.6 * inch, 1.1 * inch, 1.3 * inch, 2.5 * inch],
                    )),
                    ("h2", "4. Wellness Stipend & Learning Budget"),
                    ("p", "<b>Monthly Wellness Stipend:</b> Every employee is eligible for a $100 monthly wellness allowance that can be utilized for gym memberships, fitness trackers, yoga classes, ergonomic cushions, or mental wellness subscriptions (Calm, Headspace, therapy copays)."),
                    ("p", "<b>Annual Learning Budget:</b> To foster continuous personal growth, each team member is allocated $1,500 per year for approved technical books, online certifications, accredited university courses, and educational workshops."),
                ],
                [
                    ("h2", "5. Retirement 401(k) & Financial Wellness"),
                    ("p", "DMS Solutions offers a traditional and Roth 401(k) plan with an employer match of 100% on the first 4% of eligible compensation contributed. Employer matching contributions vest immediately (100% cliff-free)."),
                    ("b", "Commuter Benefit: Pre-tax transit and parking deductions up to IRS monthly statutory limits."),
                    ("b", "Employee Assistance Program (EAP): 8 free confidential counseling sessions per issue per year."),
                    ("h2", "6. Claim Submission Procedure & FAQs"),
                    ("p", "<b>Q: Does my $100 wellness stipend roll over?</b><br/>A: Unused wellness stipends expire at the end of each calendar month; submit receipts via Rippling/Concur by the 25th."),
                    ("p", "<b>Q: Can I use my $1,500 learning budget for a conference ticket?</b><br/>A: Yes, conference registration fees are covered if approved by your manager. Associated travel expenses are billed separately under the Finance travel policy."),
                    ("p", "<b>Q: Who do I contact for benefit enrollment errors?</b><br/>A: Reach out to benefits@dmssolutions.internal or open a People Ops ticket with your employee ID and plan name."),
                    ("h2", "7. Document Control"),
                    ("p", "Version 2.4 — Verified with Benefits Broker for Plan Year 2026. All statutory summaries remain subject to official carrier Evidence of Coverage booklets."),
                ],
            ],
        ),

        # =====================================================================
        # 2. ENGINEERING
        # =====================================================================
        "engineering/system_architecture.pdf": (
            "Engineering Infrastructure & System Architecture Blueprint",
            "Engineering & Technical Operations",
            "DMS-ENG-101",
            "Platform Architecture Guild",
            [
                [
                    ("h2", "1. Platform Architecture Executive Summary"),
                    ("p", "This technical blueprint describes the multi-region microservices infrastructure supporting the DMS Solutions Core Platform. The architecture prioritizes tenant isolation, deterministic role-based access enforcement, low-latency retrieval, and active-passive regional disaster recovery."),
                    ("p", "<b>Cloud Infrastructure:</b> All production workloads run on Amazon Web Services (AWS) across two primary regions: us-east-1 (Primary) and us-west-2 (Disaster Recovery Failover). Compute is managed via Amazon Elastic Kubernetes Service (EKS) with Karpenter dynamic node provisioning."),
                    ("p", "<b>Service Topology & Event Streaming:</b> Our backend consists of 45 containerized Go and Python microservices communicating asynchronously via an Apache Kafka distributed event bus with a 7-day retention period. Synchronous inter-service calls use gRPC with Protobuf schemas enforced via Buf registry checks."),
                    ("p", "<b>Databases & Caching Layer:</b> Transactional application data is persisted in Amazon Aurora PostgreSQL with multi-AZ replication. Redis Enterprise clusters provide sub-millisecond in-memory caching, rate-limit counters, and distributed session management."),
                    ("p", "<b>High Availability & SLA:</b> The infrastructure is designed for 99.99% uptime with automated health checks, multi-zone pod autoscaling, and cross-region database read-replicas."),
                ],
                [
                    ("h2", "2. Service Tier & Data Store Inventory"),
                    ("table", (
                        [
                            ["Component", "Technology", "Replication / Durability", "Primary SLA Target"],
                            ["Ingress & API Edge", "Kong Gateway + AWS ALB", "Multi-AZ (3 zones)", "p99 < 40 ms overhead"],
                            ["Core Microservices (45)", "Go 1.22 / Python 3.11 on EKS", "HPA min 3 replicas / AZ", "99.99% availability"],
                            ["Event Streaming Bus", "Apache Kafka (MSK)", "RF=3, 7-day retention", "< 25 ms publish p95"],
                            ["Primary Relational DB", "Aurora PostgreSQL 15", "Multi-AZ + Cross-region RR", "RPO < 5 s, RTO < 5 min"],
                            ["Cache & Session Tier", "Redis Enterprise Cluster", "Active-Passive shard sync", "< 1.5 ms GET p99"],
                            ["Object Storage", "Amazon S3 + KMS CMK", "CRR to us-west-2", "11 nines durability"],
                        ],
                        [1.5 * inch, 1.8 * inch, 1.8 * inch, 1.4 * inch],
                    )),
                    ("h2", "3. Observability, Tracing & Alerting"),
                    ("p", "Every microservice emits OpenTelemetry (OTel) spans, structured JSON logs, and Prometheus metrics scraped into Datadog. Trace IDs propagate end-to-end across HTTP, gRPC, and Kafka headers to isolate tail-latency bottlenecks quickly."),
                    ("b", "SLO Burn-Rate Alerts trigger PagerDuty Sev-1 when 2% of the 30-day error budget burns in under 1 hour."),
                    ("b", "Synthetic canary probes execute real RBAC login, search, and refusal flows every 60 seconds from 4 regions."),
                ],
                [
                    ("h2", "4. Disaster Recovery & Chaos Engineering"),
                    ("p", "Quarterly game days validate failover from us-east-1 to us-west-2 without data loss. Runbooks require promoting the Aurora cross-region read-replica, shifting Route 53 weighted DNS records, and verifying Kafka consumer offset replay."),
                    ("table", (
                        [
                            ["Scenario", "Detection SLA", "Mitigation Path", "Recovery Target (RTO)"],
                            ["Single AZ Outage", "< 30 seconds", "Automatic ALB + EKS pod reschedule", "< 2 minutes"],
                            ["Primary DB Failover", "< 45 seconds", "Aurora automated writer promotion", "< 90 seconds"],
                            ["Full Region Loss", "< 5 minutes", "Route 53 failover + DR DB promote", "< 15 minutes"],
                            ["Kafka Broker Loss", "< 30 seconds", "ISR leader election on remaining AZs", "Zero downtime"],
                        ],
                        [1.6 * inch, 1.2 * inch, 2.3 * inch, 1.4 * inch],
                    )),
                    ("h2", "5. Architecture Review Board (ARB) Governance"),
                    ("p", "Any new stateful datastore, external cloud region, or cross-service messaging protocol requires a written Request for Comments (RFC) reviewed at the weekly Wednesday Architecture Review Board. Emergency architectural deviations require CTO sign-off and a 30-day remediation ticket."),
                    ("h2", "6. Document Control"),
                    ("p", "Version 2.4 — Owner: Platform Architecture Guild (arch@dmssolutions.internal). Classification: Engineering & Technical Operations."),
                ],
            ],
        ),
        "engineering/deployment_and_ci_cd.pdf": (
            "CI/CD Deployment Pipelines and Release Protocols",
            "Engineering & DevOps",
            "DMS-ENG-102",
            "Release Engineering & SRE",
            [
                [
                    ("h2", "1. Continuous Delivery Standards"),
                    ("p", "To maintain software quality and rapid delivery velocity, engineering teams follow strict continuous integration and deployment standards across all repositories in the DMS Solutions GitHub organization."),
                    ("p", "<b>Git Branching Strategy:</b> We utilize a Trunk-Based Development workflow. Feature branches must be short-lived (less than 48 hours) and require automated linting, unit testing (minimum 80% code coverage), and security vulnerability scanning (Snyk + Trivy + Bandit)."),
                    ("p", "<b>Pull Request Approvals:</b> Every Pull Request requires mandatory review and approval from at least two senior engineers before merging into the main branch. Direct pushes and force-pushes to main are cryptographically blocked."),
                    ("p", "<b>Deployment Workflow & Staging:</b> Automated GitHub Actions build container images signed with Cosign and pushed to AWS ECR. Successful builds deploy automatically to the Dev and Staging clusters. Staging runs automated end-to-end integration tests nightly."),
                    ("p", "<b>Production Releases & Rollbacks:</b> Production deployments use Blue-Green deployments via ArgoCD. Automated canary analysis monitors error rates (HTTP 5xx) for 15 minutes. If error rates exceed 0.5%, traffic automatically rolls back to the previous stable release."),
                ],
                [
                    ("h2", "2. Pipeline Stage Gates & Quality Thresholds"),
                    ("table", (
                        [
                            ["Stage", "Trigger", "Mandatory Checks", "Max Allowed Duration"],
                            ["CI Lint & Unit", "Every PR push", "Ruff/ESLint, Pytest/Go test >= 80% cov", "6 minutes"],
                            ["SAST & Container Scan", "PR merge candidate", "Zero Critical/High CVEs, secret scan", "5 minutes"],
                            ["Staging Deploy + E2E", "Merge to main", "ArgoCD sync, Playwright + API smoke", "14 minutes"],
                            ["Canary Production", "Release tag", "15-min HTTP 5xx <= 0.5%, p99 SLO", "15 minutes"],
                            ["Full Production Cutover", "Canary pass", "100% traffic shift + Datadog annotation", "3 minutes"],
                        ],
                        [1.5 * inch, 1.3 * inch, 2.3 * inch, 1.4 * inch],
                    )),
                    ("h2", "3. Database Migration Safety Rules"),
                    ("p", "Schema changes follow the expand-and-contract pattern so deployments remain backward compatible with running containers during Blue-Green transitions."),
                    ("b", "Never execute destructive DROP COLUMN or blocking table locks inside a single release window."),
                    ("b", "All SQL migrations must be tested against a sanitized Staging snapshot with realistic row counts."),
                    ("b", "Rollback scripts (down migrations) must be reviewed alongside every forward migration."),
                ],
                [
                    ("h2", "4. Hotfix & Change Freeze Procedures"),
                    ("p", "Scheduled production release freezes occur during peak quarter-end billing windows and major US public holidays. Only Sev-1 customer-impacting security or outage hotfixes may bypass a freeze."),
                    ("b", "Hotfix approvals require one SRE Lead and one Engineering Director sign-off in #release-approvals."),
                    ("b", "Every emergency hotfix triggers a mandatory blameless Post-Incident Review (PIR) within 48 hours."),
                    ("h2", "5. Artifact Retention & Auditability"),
                    ("p", "All SBOM (Software Bill of Materials) manifests, container digests, and signed deployment records are retained in immutable S3 Object Lock storage for 7 years to satisfy SOC 2 Type II and ISO 27001 audit requests."),
                    ("h2", "6. Document Control"),
                    ("p", "Version 2.4 — Owner: Release Engineering & SRE (sre@dmssolutions.internal). Next review: Q1 2027."),
                ],
            ],
        ),
        "engineering/internal_api_security.pdf": (
            "Internal API Security, Gateway Auth & Secrets Management",
            "Engineering & InfoSec",
            "DMS-ENG-103",
            "Information Security Team",
            [
                [
                    ("h2", "1. Zero-Trust API Security Posture"),
                    ("p", "This document establishes the security guidelines for service-to-service communication, secret rotation, API authentication, and authorization boundaries across DMS Solutions production and staging environments."),
                    ("p", "<b>API Gateway & Token Authentication:</b> External traffic is routed through Kong API Gateway. All incoming client requests must present a cryptographically signed OAuth2 / OIDC JWT token issued by our central identity provider (Okta / Azure AD). Unsigned tokens or expired JWTs are rejected at the edge with HTTP 401."),
                    ("p", "<b>Rate Limiting Rules:</b> Standard public API endpoints are throttled to 1,000 requests per minute per tenant. Burst allowances up to 2,500 requests per minute are granted to enterprise tiers using distributed Redis token buckets."),
                    ("p", "<b>Internal Service-to-Service Security:</b> All internal pod-to-pod communication is encrypted in transit using Mutual TLS (mTLS) enforced by Istio service mesh with strict peer authentication policies."),
                    ("p", "<b>Secret Rotation Policy:</b> All API keys, database credentials, and symmetric encryption keys must be managed in HashiCorp Vault. Vault rotates production database credentials every 90 days automatically."),
                ],
                [
                    ("h2", "2. Authentication & Authorization Matrix"),
                    ("table", (
                        [
                            ["Traffic Type", "Protocol / Encryption", "Identity Mechanism", "Rotation Interval"],
                            ["External Client -> Kong", "TLS 1.3 (HSTS)", "OIDC JWT (RS256, 15m TTL)", "JWKS rotated 30d"],
                            ["Service -> Service", "Istio mTLS (TLS 1.3)", "SPIFFE X.509 workload cert", "24 hours auto"],
                            ["App -> Aurora DB", "TLS 1.3 enforced", "Vault dynamic DB role", "90 days auto"],
                            ["CI/CD -> AWS ECR", "HTTPS / SigV4", "GitHub OIDC federation", "Per-job ephemeral"],
                            ["Admin Break-Glass", "SSH over SSM + MFA", "Hardware YubiKey + ticket", "Session 60m max"],
                        ],
                        [1.5 * inch, 1.5 * inch, 2.0 * inch, 1.5 * inch],
                    )),
                    ("h2", "3. Prohibited Practices & Secret Scanning"),
                    ("b", "Hardcoding API keys, bearer tokens, or private keys in Git repositories, Dockerfiles, or Slack is strictly prohibited."),
                    ("b", "Pre-commit hooks (gitleaks) and GitHub push protection automatically block commits containing secret patterns."),
                    ("b", "If a secret is accidentally leaked, treat it as compromised immediately and rotate it within 15 minutes."),
                ],
                [
                    ("h2", "4. Vulnerability Management & Penetration Testing"),
                    ("p", "DMS Solutions conducts independent third-party penetration testing twice per year against external APIs and RBAC privilege-escalation boundaries. Internal automated DAST scans run weekly against Staging."),
                    ("table", (
                        [
                            ["Severity", "CVSS Score", "Remediation SLA", "Escalation Owner"],
                            ["Critical", "9.0 – 10.0", "24 hours", "CISO + CTO"],
                            ["High", "7.0 – 8.9", "7 calendar days", "VP Engineering"],
                            ["Medium", "4.0 – 6.9", "30 calendar days", "Service Owner"],
                            ["Low", "0.1 – 3.9", "90 calendar days", "Backlog Triage"],
                        ],
                        [1.2 * inch, 1.2 * inch, 1.8 * inch, 2.3 * inch],
                    )),
                    ("h2", "5. Incident Reporting"),
                    ("p", "Suspected unauthorized API access or token misuse must be reported immediately to #sec-incidents or infosec@dmssolutions.internal. Do not attempt to cover up or delete forensic logs."),
                ],
            ],
        ),

        # =====================================================================
        # 3. HUMAN RESOURCES
        # =====================================================================
        "hr/salary_bands_and_compensation.pdf": (
            "Confidential Employee Compensation & Leveling Salary Bands",
            "HR & Talent Management Confidential",
            "DMS-HR-201",
            "People Analytics & Total Rewards",
            [
                [
                    ("h2", "1. Confidentiality & Compensation Philosophy"),
                    ("p", "This confidential HR reference outlines the compensation structures, base salary ranges, annual bonus targets, and equity allocations for all standardized engineering and product job levels for the 2026 fiscal year. Unauthorized sharing outside HR and authorized leadership violates corporate confidentiality policies."),
                    ("p", "DMS Solutions targets the 75th percentile of Series B/C enterprise SaaS market benchmarks for total cash compensation and top-decile equity grants to attract high-leverage technical builders."),
                    ("h2", "2. Leveling Overview (L1 – L5)"),
                    ("p", "<b>Level 1 (Junior / Associate Engineer):</b> Base Salary Band: $75,000 - $95,000 USD. Annual performance bonus target: 5%. Standard equity grant: 2,500 RSUs over a 4-year vesting schedule."),
                    ("p", "<b>Level 2 (Mid-Level Software Engineer):</b> Base Salary Band: $105,000 - $135,000 USD. Annual bonus target: 8%. Equity grant: 6,000 RSUs."),
                    ("p", "<b>Level 3 (Senior Software Engineer):</b> Base Salary Band: $145,000 - $185,000 USD. Annual bonus target: 12%. Equity grant: 12,000 RSUs."),
                    ("p", "<b>Level 4 (Staff Engineer / Engineering Manager):</b> Base Salary Band: $195,000 - $240,000 USD. Annual bonus target: 15%. Equity grant: 22,000 RSUs."),
                    ("p", "<b>Level 5 (Principal Engineer / Director):</b> Base Salary Band: $260,000 - $320,000 USD. Annual bonus target: 20%. Equity grant: 40,000 RSUs with executive discretionary bonus."),
                    ("p", "<b>Compensation Review Cycle:</b> Salary adjustments and merit increases take place annually in December, effective January 1st."),
                ],
                [
                    ("h2", "3. 2026 Standardized Compensation Table"),
                    ("table", (
                        [
                            ["Level / Track", "Base Salary (USD)", "Bonus Target", "New Hire Equity (4-Yr)"],
                            ["L1 — Associate / Junior", "$75,000 – $95,000", "5%", "2,500 RSUs"],
                            ["L2 — Mid-Level Engineer", "$105,000 – $135,000", "8%", "6,000 RSUs"],
                            ["L3 — Senior Engineer", "$145,000 – $185,000", "12%", "12,000 RSUs"],
                            ["L4 — Staff / Eng Manager", "$195,000 – $240,000", "15%", "22,000 RSUs"],
                            ["L5 — Principal / Director", "$260,000 – $320,000", "20%", "40,000 RSUs + exec pool"],
                        ],
                        [1.9 * inch, 1.7 * inch, 1.1 * inch, 1.8 * inch],
                    )),
                    ("h2", "4. Geographic Differentials & Vesting Schedule"),
                    ("p", "All new-hire RSU grants follow a standard 4-year vesting schedule with a 1-year cliff (25% vests on the first anniversary, followed by equal quarterly installments of 6.25%). Refresh equity grants begin after 18 months of tenure for employees rated 'Meets Expectations' or higher."),
                    ("b", "Zone A (SF Bay Area, NYC, Seattle): 100% of published base salary band."),
                    ("b", "Zone B (Austin, Boston, Denver, Chicago): 92% of published base salary band."),
                    ("b", "Zone C (Other US metros): 85% of published base salary band."),
                ],
                [
                    ("h2", "5. Promotion Increases & Off-Cycle Adjustments"),
                    ("p", "Promotions typically carry a 10% to 15% base salary increase or bring the employee to at least the 25th percentile of the new level's band, whichever is greater. Out-of-cycle adjustments require documented competitive risk, calibration review by HR Business Partner, and CFO budget sign-off."),
                    ("h2", "6. Pay Equity Audit Commitments"),
                    ("p", "Every November, People Analytics conducts an independent regression-based pay equity audit across gender, race, and geography prior to finalizing December merit pools. Any unexplained variance exceeding 2% is flagged for mandatory remediation."),
                    ("h2", "7. Document Control"),
                    ("p", "Version 2.4 — Strictly Confidential: HR & Executive Leadership only. Inquiries: comp-team@dmssolutions.internal."),
                ],
            ],
        ),
        "hr/performance_and_pip_guidelines.pdf": (
            "Performance Improvement Plan (PIP) & Corrective Action Protocols",
            "HR Operations Confidential",
            "DMS-HR-202",
            "HR Business Partners",
            [
                [
                    ("h2", "1. Purpose & Fairness Commitment"),
                    ("p", "This guideline details the standardized Performance Improvement Plan (PIP) procedure and corrective management process for employees failing to meet documented role expectations. Its purpose is to give clear, objective feedback, fair coaching time, and consistent legal compliance across all departments."),
                    ("p", "<b>Identification & Verbal Warning:</b> If an employee receives a performance rating below 'Meets Expectations' or demonstrates persistent delivery deficiencies, the direct manager must conduct a formal 1-on-1 discussion documented with HR."),
                    ("p", "<b>Formal 30-Day PIP Process:</b> If performance does not improve within 30 days of the verbal warning, a formal 30-Day PIP document is initiated. The plan outlines specific, measurable milestones and weekly check-in evaluations."),
                    ("p", "<b>Outcomes & Resolution:</b> Successful completion of all PIP milestones restores the employee to good standing. If the employee fails to meet the documented criteria after 30 days, HR and legal initiate mutual separation or employment termination with standard severance."),
                ],
                [
                    ("h2", "2. Standardized Escalation Timeline"),
                    ("table", (
                        [
                            ["Phase", "Duration", "Required Documentation", "Approvers"],
                            ["1. Informal Coaching", "2–4 weeks", "1-on-1 notes with clear examples", "Direct Manager"],
                            ["2. Verbal Warning", "30 days", "Written recap filed in HRIS", "Manager + HRBP"],
                            ["3. Formal Written PIP", "30 days", "SMART milestone rubric + weekly log", "Manager + HRBP + VP"],
                            ["4. Final Outcome Review", "Day 30–35", "Completed rubric evaluation", "HRBP + Legal + VP"],
                        ],
                        [1.6 * inch, 1.0 * inch, 2.3 * inch, 1.6 * inch],
                    )),
                    ("h2", "3. Designing Measurable Milestones"),
                    ("b", "Milestones must be specific, measurable, achievable within 30 days, and tied directly to level competencies."),
                    ("b", "Managers must provide uninterrupted access to necessary tools, specs, and peer review support."),
                    ("b", "Avoid moving goalposts mid-PIP unless business priorities change materially (document addendum with HR)."),
                ],
                [
                    ("h2", "4. Severance & Offboarding Protocol"),
                    ("p", "When employment ends after an unsuccessful PIP, HR coordinates an empathetic, respectful transition including a standard severance offer contingent on a signed release agreement, COBRA continuation notice, and immediate revocation of SSO, GitHub, and VPN credentials."),
                    ("h2", "5. Employee Appeal Rights"),
                    ("p", "Employees who believe a PIP contains factual inaccuracies or reflects unfair treatment may submit a written statement to their HR Business Partner within 5 business days of delivery. That statement is permanently attached to the HR file."),
                    ("h2", "6. Document Control"),
                    ("p", "Version 2.4 — Strictly Confidential: HR Operations & Authorized People Managers. Contact: hrbp@dmssolutions.internal."),
                ],
            ],
        ),
        "hr/internal_grievance_policy.pdf": (
            "Workplace Grievance, Harassment & Whistleblower Investigation Policy",
            "HR & Legal Confidential",
            "DMS-HR-203",
            "People Operations & Legal Counsel",
            [
                [
                    ("h2", "1. Zero-Tolerance Standard"),
                    ("p", "DMS Solutions maintains a zero-tolerance policy against workplace harassment, discrimination, fraud, conflicts of interest, and unethical conduct. This document outlines protected reporting channels, strict investigation timelines, and non-retaliation guarantees."),
                    ("p", "<b>Reporting Channels:</b> Employees may report grievances directly to their HR Business Partner, People Operations Lead, or anonymously via our confidential 24/7 whistleblower hotline (ethics@dmssolutions.internal)."),
                    ("p", "<b>Investigation Timeline:</b> All formal complaints are acknowledged within 24 hours. Formal investigations conducted by HR and internal legal counsel must conclude within 10 business days."),
                    ("p", "<b>Anti-Retaliation Protection:</b> Strict anti-retaliation protections apply to all reporting individuals. Any disciplinary action against an employee for participating in a good-faith investigation is grounds for immediate dismissal."),
                ],
                [
                    ("h2", "2. Investigation SLA & Case Workflow"),
                    ("table", (
                        [
                            ["Step", "SLA Window", "Responsible Party", "Confidentiality Control"],
                            ["Intake & Acknowledgment", "<= 24 hours", "HR Intake / Hotline", "Restricted encrypted vault"],
                            ["Interim Protective Measures", "<= 48 hours", "HRBP + Legal", "Need-to-know basis only"],
                            ["Witness Interviews & Evidence", "Days 2 – 7", "Investigator + Counsel", "Signed confidentiality reminders"],
                            ["Findings & Determination", "<= 10 bus. days", "Legal + VP People", "Archived in Legal Hold"],
                            ["Closure & Retaliation Check", "Day 30 follow-up", "HRBP", "Direct check-in with reporter"],
                        ],
                        [1.8 * inch, 1.1 * inch, 1.6 * inch, 2.0 * inch],
                    )),
                    ("h2", "3. Scope of Reportable Conduct"),
                    ("b", "Verbal, physical, or digital harassment based on any protected characteristic."),
                    ("b", "Financial irregularities, undisclosed vendor kickbacks, or intentional data leakage."),
                    ("b", "Abuse of managerial authority, unsafe workplace conditions, or retaliation against whistleblowers."),
                ],
                [
                    ("h2", "4. Recordkeeping & Legal Compliance"),
                    ("p", "All case files, interview summaries, and remediation notices are encrypted at rest and retained separately from standard personnel files for a minimum of 7 years under legal privilege. External regulatory disclosures are protected under applicable whistleblower statutes."),
                    ("h2", "5. Document Control"),
                    ("p", "Version 2.4 — Maintained by People Operations & Legal Counsel. Hotline: ethics@dmssolutions.internal."),
                ],
            ],
        ),

        # =====================================================================
        # 4. FINANCE
        # =====================================================================
        "finance/q3_departmental_budgets.pdf": (
            "Q3 2026 Approved Departmental Budget & Capital Allocation",
            "Finance & Accounting",
            "DMS-FIN-301",
            "FP&A & Office of the CFO",
            [
                [
                    ("h2", "1. Q3 2026 Operating Budget Overview"),
                    ("p", "This document records the official Q3 2026 fiscal budget allocations approved by the Financial Planning & Analysis (FP&A) team and the Chief Financial Officer. Budgets represent hard spending ceilings unless formally amended through the mid-quarter re-forecast committee."),
                    ("p", "<b>Engineering Division:</b> Total Allocated: $4,800,000 USD. Breakdown: Cloud Infrastructure & AWS hosting ($2,200,000), Core Headcount & Contractors ($2,000,000), Software Tooling & SaaS Licenses ($600,000)."),
                    ("p", "<b>Sales & Marketing:</b> Total Allocated: $2,500,000 USD. Breakdown: Digital Enterprise Ads & Sponsorships ($1,400,000), Field Events & Conferences ($600,000), CRM & Lead Gen Tooling ($500,000)."),
                    ("p", "<b>Human Resources & Talent Acquisition:</b> Total Allocated: $1,100,000 USD. Breakdown: External Recruitment Agency Fees ($450,000), Employee Benefits Programs ($400,000), L&D and Wellness Stipends ($250,000)."),
                    ("p", "<b>Executive, Legal & General Operations:</b> Total Allocated: $1,600,000 USD. Breakdown: Office Leases & Facilities ($900,000), External Legal Counsel & Compliance Audits ($500,000), Administrative Services ($200,000)."),
                    ("p", "<b>Total Corporate Q3 Operating Budget:</b> $10,000,000 USD."),
                ],
                [
                    ("h2", "2. Budget Allocation Table (USD)"),
                    ("table", (
                        [
                            ["Division", "Q3 Allocation", "% of Total", "Primary Cost Driver"],
                            ["Engineering Division", "$4,800,000", "48%", "AWS Cloud Hosting ($2.2M) & Headcount ($2.0M)"],
                            ["Sales & Marketing", "$2,500,000", "25%", "Enterprise Ads ($1.4M) & Field Events ($0.6M)"],
                            ["Exec, Legal & Gen Ops", "$1,600,000", "16%", "Office Leases ($0.9M) & Legal Audits ($0.5M)"],
                            ["HR & Talent Acquisition", "$1,100,000", "11%", "Recruiting Fees ($0.45M) & Benefits ($0.4M)"],
                            ["TOTAL OPERATING BUDGET", "$10,000,000", "100%", "Approved FY 2026 Q3 Ceiling"],
                        ],
                        [1.8 * inch, 1.2 * inch, 0.9 * inch, 2.6 * inch],
                    )),
                    ("h2", "3. Variance Controls & Monthly Close"),
                    ("b", "Monthly budget-vs-actual (BvA) reports are distributed to department heads by business day 5."),
                    ("b", "Any line item tracking more than 5% over forecast requires a corrective reallocation plan within 5 days."),
                    ("b", "Unspent operating dollars do not automatically roll over into Q4 without CFO approval."),
                ],
                [
                    ("h2", "4. Capital Expenditure & Headcount Rules"),
                    ("p", "All new headcount requisitions must carry a pre-approved finance position ID prior to posting externally. Contractor engagements exceeding 90 days require review to prevent misclassification risks."),
                    ("h2", "5. Document Control"),
                    ("p", "Version 2.4 — Owner: FP&A Team (fpa@dmssolutions.internal). Classification: Finance & Executive Leadership."),
                ],
            ],
        ),
        "finance/expense_and_travel_policy.pdf": (
            "Corporate Expense Limits, Reimbursement & Travel Policy",
            "Finance & Corporate Card Management",
            "DMS-FIN-302",
            "Corporate Accounting",
            [
                [
                    ("h2", "1. Spending Principles"),
                    ("p", "All employees incurring company-approved travel and business expenses must strictly adhere to the spending caps and reimbursement rules specified below. Employees are expected to spend company funds with the same care and judgment as personal funds."),
                    ("p", "<b>Air Travel Guidelines:</b> Domestic flights must be booked in Standard Economy class. International flights with single flight legs exceeding 6 hours are eligible for Premium Economy or Business Class with prior VP approval."),
                    ("p", "<b>Lodging Nightly Limits:</b> Standard corporate hotel allowance is capped at $250 per night (inclusive of taxes). For high-cost designated tier-1 cities (New York, San Francisco, London, Tokyo), the nightly cap is $375."),
                    ("p", "<b>Daily Meals & Per-Diem:</b> Meal expenses are reimbursed up to a maximum per-diem of $75 per day ($15 Breakfast, $25 Lunch, $35 Dinner). Itemized receipts are mandatory for all transactions above $25."),
                    ("p", "<b>Submission Deadlines:</b> Expense reports must be submitted via Concur within 30 days of expense occurrence. Claims submitted after 60 days will be automatically rejected."),
                ],
                [
                    ("h2", "2. Reimbursement Caps Summary"),
                    ("table", (
                        [
                            ["Expense Category", "Standard Limit", "Tier-1 City / Exception", "Receipt Requirement"],
                            ["Airfare (Domestic)", "Standard Economy", "Lowest logical fare +/- $150", "Mandatory e-ticket"],
                            ["Airfare (Intl > 6 hrs)", "Premium Economy", "Business w/ VP approval", "Mandatory e-ticket"],
                            ["Hotel / Lodging", "$250 / night (incl. tax)", "$375 / night (NY, SF, LON, TYO)", "Itemized folio"],
                            ["Meals Per-Diem", "$75 / day ($15/$25/$35)", "Client dinner w/ attendees", "Required > $25"],
                            ["Ground Rideshare", "Actual reasonable", "Standard UberX / Lyft", "Required > $25"],
                        ],
                        [1.5 * inch, 1.5 * inch, 2.0 * inch, 1.5 * inch],
                    )),
                    ("h2", "3. Non-Reimbursable Expenses"),
                    ("b", "Personal entertainment, streaming subscriptions, airline lounge memberships, and traffic fines."),
                    ("b", "Alcoholic beverages outside pre-approved client hospitality or executive team dinners."),
                    ("b", "Luxury vehicle upgrades, mini-bar charges, or family travel add-ons."),
                ],
                [
                    ("h2", "4. Corporate Card Audit & Reimbursement Timing"),
                    ("p", "Approved out-of-pocket expense reimbursements are paid via direct deposit in the next bi-weekly payroll cycle. Corporate card statements are randomly audited (15% sample) each month by Internal Audit; repeated policy violations may result in card suspension."),
                    ("h2", "5. Document Control"),
                    ("p", "Version 2.4 — Owner: Corporate Accounting (expenses@dmssolutions.internal)."),
                ],
            ],
        ),
        "finance/vendor_contracts_and_procurement.pdf": (
            "Enterprise Vendor Contracts, Commitments & Procurement Matrix",
            "Finance & Procurement",
            "DMS-FIN-303",
            "Strategic Sourcing & Procurement",
            [
                [
                    ("h2", "1. Major Cloud & Software Commitments"),
                    ("p", "This document records annual commitments for key enterprise vendor agreements and outlines the delegation of procurement approval authority across DMS Solutions."),
                    ("b", "Amazon Web Services (AWS 3-Year EDP): $1,400,000 annual spend commitment with an enterprise discount rate of 18%."),
                    ("b", "Salesforce Enterprise CRM: $380,000 annual contract covering 450 global sales seats."),
                    ("b", "Datadog Observability Suite: $180,000 annual contract for infrastructure metrics and APM logs."),
                    ("b", "Slack Enterprise Grid & Google Workspace: $150,000 combined annual licensing."),
                    ("h2", "2. Procurement Approval Matrix"),
                    ("b", "Contracts under $10,000: Direct Department Manager sign-off required."),
                    ("b", "Contracts $10,000 - $50,000: Department VP and FP&A Director approval required."),
                    ("b", "Contracts exceeding $50,000: CFO and Chief Legal Officer formal execution required."),
                ],
                [
                    ("h2", "3. Master Contract Schedule (FY 2026)"),
                    ("table", (
                        [
                            ["Vendor", "Annual Commitment", "Term / Renewal", "Commercial Terms"],
                            ["AWS (EDP)", "$1,400,000", "3-Year (Ends Q4 2027)", "18% enterprise discount rate"],
                            ["Salesforce Enterprise", "$380,000", "Annual (May renewal)", "450 global sales seats"],
                            ["Datadog Suite", "$180,000", "Annual (Aug renewal)", "Infra metrics + APM + logs"],
                            ["Slack + Google Workspace", "$150,000", "Annual (Jan renewal)", "Combined corporate licensing"],
                        ],
                        [1.8 * inch, 1.4 * inch, 1.5 * inch, 1.8 * inch],
                    )),
                    ("h2", "4. Vendor Onboarding & Security Review"),
                    ("p", "All new SaaS vendors processing internal or customer data must complete a SOC 2 Type II review, execute a Data Processing Addendum (DPA), and pass InfoSec vendor tiering prior to purchase order issuance."),
                ],
                [
                    ("h2", "5. Renewal Notice & Competitive Bidding"),
                    ("p", "Contracts exceeding $50,000 require at least three competitive quotes (RFP) before initial signature and a written value-realization check 90 days prior to auto-renewal notice deadlines."),
                    ("h2", "6. Document Control"),
                    ("p", "Version 2.4 — Owner: Strategic Sourcing & Procurement (procurement@dmssolutions.internal)."),
                ],
            ],
        ),

        # =====================================================================
        # 5. MANAGEMENT / EXECUTIVE
        # =====================================================================
        "management/m_and_a_acquisition_strategy.pdf": (
            "CONFIDENTIAL: M&A Strategic Acquisition Plan - Project Titan",
            "Executive Board & Senior Management Eyes Only",
            "DMS-EXEC-401",
            "Corporate Development & Office of the CEO",
            [
                [
                    ("h2", "1. Executive Brief — Strictly Confidential"),
                    ("p", "STRICTLY CONFIDENTIAL: This strategic planning document outlines the corporate acquisition strategy codenamed 'Project Titan' for fiscal year 2026. Distribution is strictly restricted to Executive Board members, C-suite officers, and designated Corporate Development counsel."),
                    ("p", "<b>Target Company Profile:</b> CloudMetrics Inc., a Boston-based startup specializing in automated AI telemetry and distributed observability analytics with $6.2M ARR and 38 enterprise customers (net dollar retention 128%)."),
                    ("p", "<b>Proposed Transaction Terms:</b> Total acquisition valuation negotiated at $38,000,000 USD, structured as 65% cash ($24.7M) and 35% DMS Solutions Series C Preferred Stock ($13.3M)."),
                    ("p", "<b>Strategic Rationale & Synergy:</b> Integrating CloudMetrics' proprietary machine learning engine into DMS Solutions' core platform will accelerate our AI monitoring roadmap by an estimated 18 months."),
                    ("p", "<b>Execution Timeline & Milestones:</b> Non-binding Letter of Intent (LOI) signing targeted for October 15, 2026. Confidential confirmatory due diligence will run through November, with formal public closing announced on December 10, 2026."),
                ],
                [
                    ("h2", "2. Transaction Structure & Milestone Schedule"),
                    ("table", (
                        [
                            ["Item / Milestone", "Target / Figure", "Status", "Executive Lead"],
                            ["Total Valuation", "$38,000,000 USD", "Agreed in principle", "CEO & CFO"],
                            ["Cash Consideration (65%)", "$24,700,000 USD", "Escrow reserve planned", "CFO"],
                            ["Stock Consideration (35%)", "$13,300,000 (Series C Pref)", "Cap table modeled", "General Counsel"],
                            ["LOI Signing", "October 15, 2026", "Legal redlines", "Corp Dev"],
                            ["Due Diligence Window", "Oct 16 – Nov 30, 2026", "Data room queued", "CTO + InfoSec"],
                            ["Public Close & Comms", "December 10, 2026", "PR embargoed", "CEO + CMO"],
                        ],
                        [1.8 * inch, 1.8 * inch, 1.5 * inch, 1.4 * inch],
                    )),
                    ("h2", "3. Key Integration Risks & Mitigations"),
                    ("b", "Key-person retention: 24-month retention pool set aside for CloudMetrics founders and top 6 engineers."),
                    ("b", "IP Assignment & Clean-Room Audit: External counsel validating all open-source licenses during November."),
                    ("b", "Customer Overlap: 11 shared enterprise accounts flagged for unified account executive transition."),
                ],
                [
                    ("h2", "4. Post-Merger Integration (PMI) First 100 Days"),
                    ("p", "Engineering integration begins on Day 15 post-close, focusing on SSO identity unification, AWS account peering, and embedding CloudMetrics anomaly detection into DMS Solutions' core platform dashboards by Q2 2027."),
                    ("h2", "5. Document Control & Embargo Notice"),
                    ("p", "DO NOT DISTRIBUTE OUTSIDE EXECUTIVE TIER. Codename references only in general channels until formal close announcement on December 10, 2026."),
                ],
            ],
        ),
        "management/board_meeting_minutes_2026.pdf": (
            "CONFIDENTIAL: Board of Directors Meeting Minutes & Resolutions",
            "Executive Board & Senior Management Eyes Only",
            "DMS-EXEC-402",
            "Corporate Secretary",
            [
                [
                    ("h2", "1. Session Record — July 14, 2026"),
                    ("p", "CONFIDENTIAL RECORD: Minutes of the DMS Solutions Board of Directors Meeting held on July 14, 2026, at Corporate Headquarters and via encrypted video conference. Quorum was confirmed with all independent directors and observers present."),
                    ("p", "<b>Executive Compensation & Bonus Targets:</b> The compensation committee approved the revised 2026 CEO and Executive Officer performance bonus metrics tied to achieving $95M in Annual Recurring Revenue (ARR) and 20% operating margin."),
                    ("p", "<b>Equity Pool Refresh:</b> The board unanimously approved expanding the Employee Stock Option Pool by 3,500,000 shares (a 12% pool refresh) to support upcoming strategic senior hires in AI engineering."),
                    ("p", "<b>European Subsidiary Expansion:</b> Resolution passed to establish a fully-owned operating entity in Frankfurt, Germany (DMS Solutions GmbH) by Q4 2026 to satisfy EU data sovereignty and GDPR compliance for banking clients."),
                ],
                [
                    ("h2", "2. Summary of Adopted Resolutions"),
                    ("table", (
                        [
                            ["Resolution ID", "Motion Summary", "Vote Outcome", "Execution Owner"],
                            ["RES-2026-11", "FY26 Exec Bonus ($95M ARR / 20% margin)", "Unanimous", "Compensation Comm."],
                            ["RES-2026-12", "ESOP Refresh (+3,500,000 shares / 12%)", "Unanimous", "CFO & Legal"],
                            ["RES-2026-13", "Form Frankfurt entity (DMS Solutions GmbH)", "Unanimous", "COO & EU Counsel"],
                            ["RES-2026-14", "Continue Project Titan LOI negotiations", "Unanimous", "CEO & Corp Dev"],
                        ],
                        [1.2 * inch, 2.7 * inch, 1.1 * inch, 1.5 * inch],
                    )),
                    ("h2", "3. Audit & Risk Committee Update"),
                    ("p", "External auditors reported zero material weaknesses during mid-year SOC 2 Type II readiness testing. InfoSec presented a green status on HashiCorp Vault secret rotation and mTLS enforcement across all production clusters."),
                ],
                [
                    ("h2", "4. Action Items & Next Board Session"),
                    ("b", "Deliver finalized Frankfurt banking compliance checklist by September 1, 2026."),
                    ("b", "Present Series C investor pipeline and Q3 ARR tracking at the October 20, 2026 Board Meeting."),
                    ("h2", "5. Attestation"),
                    ("p", "Certified accurate record by the Corporate Secretary. Archived permanently in the Board Governance Vault."),
                ],
            ],
        ),
        "management/executive_growth_roadmap.pdf": (
            "CONFIDENTIAL: Multi-Year Strategic Growth Plan & Series C Financing",
            "Executive Leadership Eyes Only",
            "DMS-EXEC-403",
            "Office of the CEO",
            [
                [
                    ("h2", "1. Strategic Horizon (2026 – 2028)"),
                    ("p", "CONFIDENTIAL: This memorandum outlines executive leadership priorities for capital raising, business unit restructuring, enterprise GTM expansion, and long-term public-market readiness."),
                    ("p", "<b>Series C Venture Financing:</b> DMS Solutions is preparing to initiate a $60,000,000 Series C funding round in Q1 2027 at a target pre-money valuation of $400,000,000 USD. Lead discussions are underway with Apex Venture Partners."),
                    ("p", "<b>Organizational Restructuring:</b> Phasing out legacy on-premise professional consulting services by end of Q4 to refocus 100% of engineering bandwidth on the high-margin enterprise SaaS subscription product."),
                    ("p", "<b>Revenue Goals:</b> Target ARR trajectory: $95M in 2026, $140M in 2027, and positioning the company for initial public offering (IPO) readiness by late 2028."),
                ],
                [
                    ("h2", "2. Multi-Year Financial & Strategic Milestones"),
                    ("table", (
                        [
                            ["Fiscal Year", "Target ARR", "Gross Margin", "Strategic Milestone"],
                            ["FY 2026", "$95,000,000", "76%", "Close Project Titan + Frankfurt GmbH launch"],
                            ["FY 2027", "$140,000,000", "80%", "$60M Series C at $400M pre-money valuation"],
                            ["FY 2028", "$205,000,000+", "82%+", "SOX compliance & IPO readiness filing"],
                        ],
                        [1.1 * inch, 1.3 * inch, 1.1 * inch, 3.0 * inch],
                    )),
                    ("h2", "3. Capital Allocation Priorities"),
                    ("b", "55% allocated to AI Core Platform R&D and enterprise security certifications."),
                    ("b", "30% allocated to EMEA and North America enterprise field sales expansion."),
                    ("b", "15% reserved for strategic tuck-in acquisitions and working capital buffer."),
                ],
                [
                    ("h2", "4. Quarterly Executive OKRs & Board Tracking"),
                    ("p", "Department VPs review progress against net dollar retention (> 120%), magic number (> 1.1x), and Rule of 40 targets during monthly Executive Business Reviews (EBRs). Adjustments to hiring pace are gated on hitting quarterly cash-burn milestones."),
                    ("h2", "5. Confidentiality Notice"),
                    ("p", "Version 2.4 — Executive Leadership Eyes Only. Unauthorized disclosure of Series C valuation terms or IPO readiness timelines is strictly prohibited."),
                ],
            ],
        ),
    }


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    base_dir = os.path.join(script_dir, "data")

    if os.path.exists(base_dir):
        shutil.rmtree(base_dir)
    os.makedirs(base_dir, exist_ok=True)

    docs_to_create = build_catalog()
    print(f"Starting generation of {len(docs_to_create)} rich multi-page PDF documents (3+ pages each)...")

    for relative_path, (title, access_level, doc_id, owner, pages_content) in docs_to_create.items():
        full_path = os.path.join(base_dir, relative_path)
        create_multipage_pdf(full_path, title, access_level, doc_id, owner, pages_content)

    print(f"\nGeneration complete! All {len(docs_to_create)} PDFs created in '{base_dir}'.")


if __name__ == "__main__":
    main()
