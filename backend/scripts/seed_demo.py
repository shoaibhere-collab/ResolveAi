"""Seed a fictional CloudDesk demo workspace.

This script is safe to run more than once. It finds the CloudDesk company by
its slug, then creates only the demo users, conversations, messages and tickets
that are missing. It never deletes data and never changes records that it did
not create.

Customers are stored as users with the existing ``viewer`` role, because the
schema has no separate customer model. Team members use ``owner``, ``admin``
and ``agent``. Conversation priorities are not part of the conversation table;
priorities are set on the sample tickets, where the schema supports them.

Run from the ``backend`` directory:

    .venv/Scripts/python.exe -m scripts.seed_demo
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models import (
    Company,
    Conversation,
    KnowledgeDocument,
    Message,
    Ticket,
    User,
)
from app.services import knowledge_document as knowledge_document_service

COMPANY_SLUG = "clouddesk"
COMPANY_NAME = "CloudDesk"
DEMO_PASSWORD = os.environ.get("SEED_DEMO_PASSWORD", "").strip()
if not DEMO_PASSWORD:
    raise SystemExit(
        "SEED_DEMO_PASSWORD is required to seed demo data. "
        "Set it in the environment before running this script."
    )
DEMO_EMAIL_DOMAIN = "clouddesk.test"

Sender = Literal["customer", "agent", "system"]


@dataclass(frozen=True)
class DemoUser:
    email: str
    full_name: str
    role: str


@dataclass(frozen=True)
class DemoConversation:
    title: str
    customer_email: str
    assigned_email: str | None
    status: str
    messages: list[tuple[Sender, str]] = field(default_factory=list)


TEAM = [
    DemoUser(f"demo.owner@{DEMO_EMAIL_DOMAIN}", "Dana Whitfield", "owner"),
    DemoUser(f"demo.admin@{DEMO_EMAIL_DOMAIN}", "Marcus Lee", "admin"),
    DemoUser(f"demo.agent@{DEMO_EMAIL_DOMAIN}", "Priya Raman", "agent"),
    DemoUser(f"demo.agent2@{DEMO_EMAIL_DOMAIN}", "Tom Becker", "agent"),
    DemoUser(f"demo.agent3@{DEMO_EMAIL_DOMAIN}", "Elena Rossi", "agent"),
]

CUSTOMERS = [
    DemoUser("amelia.hart@brightpath.test", "Amelia Hart", "viewer"),
    DemoUser("noah.fischer@northstar.test", "Noah Fischer", "viewer"),
    DemoUser("sofia.mendes@lumenlabs.test", "Sofia Mendes", "viewer"),
    DemoUser("james.okafor@harborline.test", "James Okafor", "viewer"),
    DemoUser("lena.hoffmann@kiteworks.test", "Lena Hoffmann", "viewer"),
    DemoUser("ravi.patel@orbitfoods.test", "Ravi Patel", "viewer"),
    DemoUser("grace.kim@pinecrest.test", "Grace Kim", "viewer"),
    DemoUser("omar.haddad@cobaltworks.test", "Omar Haddad", "viewer"),
]

CONVERSATIONS = [
    DemoConversation(
        "Refund for duplicate charge on INV-20418",
        "amelia.hart@brightpath.test",
        "demo.agent@clouddesk.test",
        "open",
        [
            ("customer", "Hi team, our card was charged twice for invoice INV-20418 on 2 December. Both payments show as completed. Could you refund the duplicate?"),
            ("agent", "Hello Amelia, thanks for the details. I can see two captures of $148.00 on the same invoice. I have sent the duplicate to our billing queue for a refund."),
            ("customer", "Thank you. How long does the refund usually take?"),
            ("agent", "Most refunds reach the card in 5 to 7 business days. I will keep this thread open and confirm when the credit is issued."),
        ],
    ),
    DemoConversation(
        "Login code never arrives for admin account",
        "noah.fischer@northstar.test",
        "demo.admin@clouddesk.test",
        "open",
        [
            ("customer", "Our admin account is locked and the one-time code never arrives. We checked the spam folder. This is blocking our Monday rollout."),
            ("agent", "I am sorry for the delay. I have checked the delivery log and the code was rejected by your mail filter. I will switch the account to a verified backup address."),
            ("customer", "The backup address is ops@northstar.test. Please confirm before you send anything."),
            ("agent", "Confirmed. The code is now going to ops@northstar.test. Please try again and tell me if it arrives."),
        ],
    ),
    DemoConversation(
        "CSV export fails at 12,000 rows",
        "sofia.mendes@lumenlabs.test",
        "demo.agent2@clouddesk.test",
        "pending",
        [
            ("customer", "Every CSV export above roughly 12,000 rows stops with a generic error. Smaller exports work."),
            ("agent", "Thanks for the report. The job log shows a timeout while writing the file. I am testing the export in smaller batches."),
            ("agent", "Could you confirm the exact filters you used? That will help me repeat the failure."),
            ("customer", "Filter was: all conversations, 1 November to 30 November, all statuses."),
            ("agent", "Received. I have reproduced it with those filters and passed the batch limit issue to the platform team."),
        ],
    ),
    DemoConversation(
        "Change plan from monthly to annual",
        "james.okafor@harborline.test",
        None,
        "open",
        [
            ("customer", "We would like to move from the monthly Growth plan to annual billing before the next renewal."),
            ("customer", "Can the unused part of this month be credited to the annual invoice?"),
            ("agent", "Happy to help. Annual billing saves 20 percent. The remaining monthly balance can be applied as a credit on the annual invoice."),
            ("customer", "That works. Please send the quote to our finance contact, finance@harborline.test."),
        ],
    ),
    DemoConversation(
        "Invoice PDF shows the wrong billing address",
        "lena.hoffmann@kiteworks.test",
        "demo.agent3@clouddesk.test",
        "closed",
        [
            ("customer", "The November invoice PDF still shows our old Berlin address. Our finance team cannot process it."),
            ("agent", "I have updated the billing profile to the address in your account settings and regenerated the November invoice."),
            ("customer", "The new PDF is correct now. Thank you."),
            ("agent", "You are welcome. I will close this thread. Reply here if the December invoice needs the same check."),
        ],
    ),
    DemoConversation(
        "Mobile app logs out after every update",
        "ravi.patel@orbitfoods.test",
        "demo.agent@clouddesk.test",
        "open",
        [
            ("customer", "After the last two app updates, everyone gets logged out when they reopen the app. It happens on iPhone and Android."),
            ("agent", "Thanks for flagging this. Which app version and iOS or Android version are you on?"),
            ("customer", "App 4.8.1 on iOS 18.2, and app 4.8.0 on Android 15."),
            ("agent", "I have passed both versions to the mobile team. As a workaround, keep the app open in the background until the next patch."),
        ],
    ),
    DemoConversation(
        "Request to enable SSO for 40 seats",
        "grace.kim@pinecrest.test",
        "demo.admin@clouddesk.test",
        "pending",
        [
            ("customer", "We are moving to Okta and need SAML SSO enabled for all 40 seats before January."),
            ("agent", "We can enable SSO on your plan. Please send the Okta metadata URL and the email domain you want to enforce."),
            ("customer", "Metadata is ready. The domain is pinecrest.test. Should I paste the XML here or use a secure upload?"),
            ("agent", "A secure upload is better. I have sent a one-time upload link to your admin email."),
        ],
    ),
    DemoConversation(
        "Webhook retries send duplicate events",
        "omar.haddad@cobaltworks.test",
        None,
        "open",
        [
            ("customer", "Our endpoint received the same message.created event four times last night. We return 200, but retries still happen."),
            ("agent", "Thanks. Duplicate delivery can occur when the first response takes longer than 10 seconds. Do your logs show the response time?"),
            ("customer", "The first call took 14 seconds because of a database lock. The retries came at 1, 5 and 15 minutes."),
            ("agent", "That explains it. We will add an event ID header so you can de-duplicate safely. I will confirm when it is live."),
        ],
    ),
    DemoConversation(
        "Seat count is one higher than our team",
        "amelia.hart@brightpath.test",
        "demo.agent3@clouddesk.test",
        "pending",
        [
            ("customer", "Billing shows 18 seats but we only have 17 active teammates. One seat looks like a former contractor."),
            ("agent", "I found an active seat for a contractor whose invite was never accepted. I can remove it and credit the month."),
            ("customer", "Yes please. The contractor left in October."),
            ("agent", "The seat is removed and a prorated credit is ready for the next invoice. I am waiting for billing approval."),
        ],
    ),
    DemoConversation(
        "Cannot invite contractors with plus addresses",
        "noah.fischer@northstar.test",
        "demo.agent2@clouddesk.test",
        "closed",
        [
            ("customer", "Invites fail for addresses like noah+contractor@northstar.test. The form says the email is invalid."),
            ("agent", "Our invite form rejected the plus sign. This is fixed now and plus addresses work."),
            ("customer", "Just tested it. The invite went through."),
            ("agent", "Great. Closing this one. Thanks for the clear report."),
        ],
    ),
    DemoConversation(
        "Data import from Zendesk stalls at 60 percent",
        "sofia.mendes@lumenlabs.test",
        None,
        "pending",
        [
            ("customer", "Our Zendesk import stops at 60 percent every time. The status page still says running."),
            ("agent", "I can see the job waiting on attachments. One archive is larger than the 2 GB limit."),
            ("customer", "Can we import without attachments and add them later?"),
            ("agent", "Yes. I will restart the job with attachments excluded. The ticket history will be complete; files can be uploaded in a second pass."),
        ],
    ),
    DemoConversation(
        "Need a copy of last year's audit log",
        "james.okafor@harborline.test",
        "demo.admin@clouddesk.test",
        "closed",
        [
            ("customer", "Our auditor needs the full audit log for 2025 in CSV format."),
            ("agent", "I have generated the export and shared it through the secure download link, valid for 24 hours."),
            ("customer", "Downloaded and checked. The file has the date range we need."),
            ("agent", "Good. Closing this request. Ask again if the auditor needs a signed copy."),
        ],
    ),
    DemoConversation(
        "Two-factor reset for a locked-out teammate",
        "lena.hoffmann@kiteworks.test",
        "demo.agent@clouddesk.test",
        "open",
        [
            ("customer", "A teammate lost their phone and cannot pass two-factor. They are locked out of the admin console."),
            ("agent", "I can reset two-factor after identity verification. Please confirm the teammate's email and the last four digits of the company phone on file."),
            ("customer", "Email is max.weber@kiteworks.test. Phone ends 4417."),
            ("agent", "Verified. The reset is issued and the teammate must set up a new authenticator within 24 hours."),
        ],
    ),
    DemoConversation(
        "Slack alerts stop after midnight",
        "ravi.patel@orbitfoods.test",
        "demo.agent2@clouddesk.test",
        "pending",
        [
            ("customer", "Slack alerts stop arriving after midnight and start again around 8 AM. Nobody changed the integration."),
            ("agent", "Do you use a Slack workflow that mutes the channel overnight?"),
            ("customer", "Not that we know of. The integration page shows connected the whole time."),
            ("agent", "I am checking the delivery log for those hours. If the pause is on our side, I will move the alerts to a new queue."),
        ],
    ),
    DemoConversation(
        "Custom domain email arrives in spam",
        "grace.kim@pinecrest.test",
        None,
        "open",
        [
            ("customer", "Password reset emails from our custom domain land in spam for about a third of users."),
            ("agent", "That usually points to SPF or DKIM. I checked the domain and the DKIM record is missing."),
            ("customer", "Our DNS provider shows an old DKIM key. Can you send the current record?"),
            ("agent", "Sent to your admin address. Add it, then tell me and I will re-check the domain."),
        ],
    ),
    DemoConversation(
        "API rate limit too low for nightly sync",
        "omar.haddad@cobaltworks.test",
        "demo.agent3@clouddesk.test",
        "open",
        [
            ("customer", "Our nightly sync hits the 120 requests per minute limit and backs up for hours."),
            ("agent", "I can raise the limit to 300 for your workspace while we review a lasting fix."),
            ("customer", "Please do. We do not need more than 250 in practice."),
            ("agent", "The temporary limit is active. I will confirm the permanent change with the platform team this week."),
        ],
    ),
    DemoConversation(
        "Delete personal data for a former employee",
        "amelia.hart@brightpath.test",
        "demo.admin@clouddesk.test",
        "closed",
        [
            ("customer", "Please delete all personal data for a former employee, including messages and attachments."),
            ("agent", "Request received. We need written approval from your data protection contact before deletion."),
            ("customer", "Approval is attached from our DPO. Reference case BR-5521."),
            ("agent", "Approved and completed. We kept only the anonymized audit entry required for compliance."),
        ],
    ),
    DemoConversation(
        "Attachment upload fails on files over 20 MB",
        "noah.fischer@northstar.test",
        "demo.agent@clouddesk.test",
        "open",
        [
            ("customer", "Uploads over 20 MB fail with a network error, even on a fast connection."),
            ("agent", "The editor sends large files in one request. Does the failure also happen in a private window?"),
            ("customer", "Yes, same error. A 19 MB file works, 21 MB fails."),
            ("agent", "That matches a 20 MB gateway limit. I am testing a chunked upload that should support files up to 100 MB."),
        ],
    ),
    DemoConversation(
        "Billing contact needs to change",
        "sofia.mendes@lumenlabs.test",
        None,
        "closed",
        [
            ("customer", "Invoices should go to our new finance team address, not to the old office manager."),
            ("agent", "I have changed the billing contact to finance@lumenlabs.test and resent the last invoice."),
            ("customer", "Received. The new contact is correct."),
            ("agent", "Closing this thread. Future invoices will use the new address."),
        ],
    ),
    DemoConversation(
        "Trial ended before our evaluation finished",
        "james.okafor@harborline.test",
        "demo.agent2@clouddesk.test",
        "pending",
        [
            ("customer", "Our 14-day trial ended during a security review. We need two more weeks to finish testing."),
            ("agent", "I can extend the trial by 14 days without a card. The workspace data is still available."),
            ("customer", "That would help. We are waiting on our legal team until the 20th."),
            ("agent", "The extension is applied until the 20th. I will send a reminder two days before it ends."),
        ],
    ),
    DemoConversation(
        "German date format in reports",
        "lena.hoffmann@kiteworks.test",
        "demo.agent3@clouddesk.test",
        "open",
        [
            ("customer", "Reports show US dates even when the workspace language is German. Our team reads 03.12.2026 as 3 December."),
            ("agent", "I can see the report uses a fixed date pattern. The account language is German, so this is a defect."),
            ("customer", "Please also check the CSV export. The file has the same problem."),
            ("agent", "Confirmed in both places. I have sent it to engineering and will update this thread when the fix ships."),
        ],
    ),
    DemoConversation(
        "Cannot reassign a ticket to another team",
        "ravi.patel@orbitfoods.test",
        None,
        "closed",
        [
            ("customer", "When I change the assignee, the ticket jumps back to the original agent after saving."),
            ("agent", "That happened when the agent had no access to the ticket's mailbox. I added the mailbox permission."),
            ("customer", "Reassignment works now. Thank you."),
            ("agent", "Thanks for confirming. I will close the thread."),
        ],
    ),
    DemoConversation(
        "SAML metadata expiry warning",
        "grace.kim@pinecrest.test",
        "demo.admin@clouddesk.test",
        "pending",
        [
            ("customer", "We get a warning that our SAML metadata expires in 10 days. Do we need to upload it again?"),
            ("agent", "Yes. Your identity provider signs the metadata with a certificate that rotates soon."),
            ("customer", "Can we upload the new metadata before the old one expires without downtime?"),
            ("agent", "Yes. Upload the new file and keep the old certificate active for 24 hours. I will check the login flow after you do."),
        ],
    ),
    DemoConversation(
        "Weekly digest is missing closed conversations",
        "omar.haddad@cobaltworks.test",
        "demo.agent@clouddesk.test",
        "closed",
        [
            ("customer", "The Monday digest leaves out closed conversations, so our managers see lower volumes than the dashboard."),
            ("agent", "The digest only counted open and pending threads. I have changed it to include all statuses."),
            ("customer", "The digest this morning included the closed ones. Fixed."),
            ("agent", "Good. Closing this thread."),
        ],
    ),
    DemoConversation(
        "Urgent: production inbox stopped receiving email",
        "amelia.hart@brightpath.test",
        "demo.agent@clouddesk.test",
        "open",
        [
            ("customer", "Our production inbox has received no email for 40 minutes. Customers are calling. Please check now."),
            ("agent", "I am on it. Our mail provider shows a delivery pause for your domain and I have escalated to the on-call engineer."),
            ("agent", "The provider accepted the mail again at 14:32. I am replaying the delayed messages into your inbox now."),
            ("customer", "We see messages arriving. Please confirm nothing was lost."),
            ("agent", "Replay is complete: 23 delayed messages were delivered and none were rejected. I will keep this open until you confirm the counts."),
        ],
    ),
]


@dataclass(frozen=True)
class DemoTicket:
    subject: str
    description: str
    status: str
    priority: str
    created_by_email: str
    assigned_email: str | None
    conversation_title: str | None


TICKETS = [
    DemoTicket(
        "Refund approval for duplicate charge on INV-20418",
        "Finance must approve the $148.00 duplicate capture refund and confirm the card credit.",
        "open",
        "high",
        "amelia.hart@brightpath.test",
        "demo.agent@clouddesk.test",
        "Refund for duplicate charge on INV-20418",
    ),
    DemoTicket(
        "SSO onboarding for Pinecrest",
        "Upload Okta metadata and verify enforcement for pinecrest.test before January.",
        "pending",
        "normal",
        "grace.kim@pinecrest.test",
        "demo.admin@clouddesk.test",
        "Request to enable SSO for 40 seats",
    ),
    DemoTicket(
        "Zendesk migration attachment limit",
        "Restart the stalled import without attachments, then plan a second pass for files.",
        "pending",
        "urgent",
        "sofia.mendes@lumenlabs.test",
        "demo.agent2@clouddesk.test",
        "Data import from Zendesk stalls at 60 percent",
    ),
    DemoTicket(
        "Audit log export for 2025",
        "Provide the full 2025 audit log as CSV through a secure link for the external auditor.",
        "resolved",
        "low",
        "james.okafor@harborline.test",
        "demo.admin@clouddesk.test",
        "Need a copy of last year's audit log",
    ),
    DemoTicket(
        "Production email delivery outage",
        "Mail was paused for 40 minutes. Replay the delayed messages and confirm no loss.",
        "open",
        "urgent",
        "amelia.hart@brightpath.test",
        "demo.agent@clouddesk.test",
        "Urgent: production inbox stopped receiving email",
    ),
    DemoTicket(
        "Billing address correction",
        "Update the billing profile and regenerate the November invoice PDF.",
        "closed",
        "normal",
        "lena.hoffmann@kiteworks.test",
        "demo.agent3@clouddesk.test",
        "Invoice PDF shows the wrong billing address",
    ),
]


DEMO_DOCUMENTS = [
    (
        "Refund and Billing Policy",
        "refund-billing-policy.txt",
        """Refund and Billing Policy

Duplicate charges are refunded to the original payment method after the
billing team confirms the extra capture. Refunds usually reach the card in
5 to 7 business days. Customers can ask for a monthly plan to move to annual
billing before renewal; the unused monthly balance is applied as a credit on
the annual invoice. Billing address changes are made in account settings, and
the latest invoice can be regenerated after the profile is updated.""",
    ),
    (
        "Account Security and Two-Factor Authentication",
        "account-security-2fa.txt",
        """Account Security and Two-Factor Authentication

If a one-time login code does not arrive, check the delivery log and the
customer mail filter first. Support can switch the account to a verified
backup address. When a teammate loses their authenticator device, reset
two-factor only after identity verification. Ask for the teammate email and
the last four digits of the company phone on file. The teammate must set up a
new authenticator within 24 hours.""",
    ),
    (
        "Email Delivery and Inbox Troubleshooting",
        "email-delivery-inbox.txt",
        """Email Delivery and Inbox Troubleshooting

When a production inbox stops receiving mail, check the mail provider for a
delivery pause and escalate to the on-call engineer. After the provider accepts
mail again, replay delayed messages and confirm none were lost. Password reset
emails that land in spam often point to a missing SPF or DKIM record. Send the
current DKIM record to the admin and re-check the domain after it is added.""",
    ),
    (
        "API Limits and Webhook Delivery",
        "api-webhooks-guide.txt",
        """API Limits and Webhook Delivery

The default API rate limit is 120 requests per minute. Support can raise it to
300 for a workspace while a permanent change is reviewed. Webhook retries can
create duplicate events when the first response takes longer than 10 seconds.
Include an event ID header so receivers can de-duplicate safely. For nightly
syncs, keep the temporary limit active until the platform team confirms the
permanent limit.""",
    ),
]


def _get_or_create_company(session: Session) -> tuple[Company, bool]:
    company = session.scalar(select(Company).where(Company.slug == COMPANY_SLUG))
    if company:
        return company, False

    company = Company(name=COMPANY_NAME, slug=COMPANY_SLUG)
    session.add(company)
    session.flush()
    return company, True


def _get_or_create_user(
    session: Session, company: Company, demo: DemoUser
) -> tuple[User, bool]:
    user = session.scalar(
        select(User).where(
            User.company_id == company.id, User.email == demo.email
        )
    )
    if user:
        return user, False

    user = User(
        company_id=company.id,
        email=demo.email,
        full_name=demo.full_name,
        role=demo.role,
        hashed_password=hash_password(DEMO_PASSWORD),
        is_active=True,
    )
    session.add(user)
    session.flush()
    return user, True


def _get_or_create_conversation(
    session: Session,
    company: Company,
    demo: DemoConversation,
    customer: User,
    assignee: User | None,
    created_at: datetime,
) -> tuple[Conversation, bool]:
    conversation = session.scalar(
        select(Conversation).where(
            Conversation.company_id == company.id,
            Conversation.title == demo.title,
            Conversation.user_id == customer.id,
        )
    )
    if conversation:
        return conversation, False

    conversation = Conversation(
        company_id=company.id,
        user_id=customer.id,
        assigned_to_user_id=assignee.id if assignee else None,
        title=demo.title,
        status=demo.status,
        created_at=created_at,
        updated_at=created_at,
    )
    session.add(conversation)
    session.flush()
    return conversation, True


def _add_missing_messages(
    session: Session,
    conversation: Conversation,
    demo: DemoConversation,
    customer: User,
    assignee: User | None,
    fallback_agent: User,
    started_at: datetime,
) -> int:
    existing = set(
        session.scalars(
            select(Message.content).where(
                Message.company_id == conversation.company_id,
                Message.conversation_id == conversation.id,
            )
        ).all()
    )

    created = 0
    latest = started_at
    for index, (sender, content) in enumerate(demo.messages):
        if content in existing:
            continue

        if sender == "customer":
            sender_type = "user"
            sender_user_id = customer.id
        elif sender == "agent":
            sender_type = "agent"
            sender_user_id = (assignee or fallback_agent).id
        else:
            sender_type = "system"
            sender_user_id = None

        stamp = started_at + timedelta(minutes=12 * index)
        session.add(
            Message(
                company_id=conversation.company_id,
                conversation_id=conversation.id,
                sender_type=sender_type,
                sender_user_id=sender_user_id,
                content=content,
                created_at=stamp,
                updated_at=stamp,
            )
        )
        created += 1
        latest = stamp

    if created:
        conversation.updated_at = latest
    return created


def _get_or_create_ticket(
    session: Session,
    company: Company,
    demo: DemoTicket,
    creator: User | None,
    assignee: User | None,
    conversation: Conversation | None,
    created_at: datetime,
) -> tuple[Ticket, bool]:
    ticket = session.scalar(
        select(Ticket).where(
            Ticket.company_id == company.id, Ticket.subject == demo.subject
        )
    )
    if ticket:
        return ticket, False

    ticket = Ticket(
        company_id=company.id,
        conversation_id=conversation.id if conversation else None,
        created_by_user_id=creator.id if creator else None,
        assigned_to_user_id=assignee.id if assignee else None,
        subject=demo.subject,
        description=demo.description,
        status=demo.status,
        priority=demo.priority,
        created_at=created_at,
        updated_at=created_at,
    )
    session.add(ticket)
    session.flush()
    return ticket, True


def _seed_knowledge_documents(session: Session, company: Company) -> int:
    """Add demo knowledge documents only when the company has none."""
    existing = session.scalar(
        select(KnowledgeDocument.id).where(KnowledgeDocument.company_id == company.id)
    )
    if existing is not None:
        return 0

    settings = get_settings()
    created = 0
    for title, filename, text in DEMO_DOCUMENTS:
        knowledge_document_service.upload_document(
            session,
            company.id,
            title=title,
            source_url=None,
            filename=filename,
            content_type="text/plain",
            data=text.encode("utf-8"),
            storage_dir=settings.knowledge_storage_path,
            max_size=settings.knowledge_max_file_size_bytes,
            chunk_size=settings.knowledge_chunk_size,
            chunk_overlap=settings.knowledge_chunk_overlap,
            embedding_batch_size=settings.embedding_batch_size,
            embedding_model=settings.embedding_model,
        )
        created += 1
    return created


def seed() -> dict[str, int]:
    session_factory = get_session_factory()
    counts = {
        "companies_created": 0,
        "users_created": 0,
        "conversations_created": 0,
        "messages_created": 0,
        "tickets_created": 0,
        "documents_created": 0,
        "conversations_skipped": 0,
    }
    base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    with session_factory() as session:
        try:
            company, created = _get_or_create_company(session)
            counts["companies_created"] += int(created)

            users: dict[str, User] = {}
            for demo in TEAM + CUSTOMERS:
                user, created = _get_or_create_user(session, company, demo)
                users[demo.email] = user
                counts["users_created"] += int(created)

            fallback_agent = users[TEAM[2].email]
            conversations: dict[str, Conversation] = {}

            for index, demo in enumerate(CONVERSATIONS):
                customer = users[demo.customer_email]
                assignee = users[demo.assigned_email] if demo.assigned_email else None
                started_at = base - timedelta(days=(index % 14) + 1, hours=index % 8)
                conversation, created = _get_or_create_conversation(
                    session, company, demo, customer, assignee, started_at
                )
                conversations[demo.title] = conversation
                counts["conversations_created"] += int(created)
                counts["conversations_skipped"] += int(not created)

                counts["messages_created"] += _add_missing_messages(
                    session,
                    conversation,
                    demo,
                    customer,
                    assignee,
                    fallback_agent,
                    started_at,
                )

            for index, demo in enumerate(TICKETS):
                creator = users.get(demo.created_by_email)
                assignee = users.get(demo.assigned_email) if demo.assigned_email else None
                conversation = conversations.get(demo.conversation_title or "")
                ticket_at = base - timedelta(days=(index % 7) + 1, hours=index)
                _, created = _get_or_create_ticket(
                    session,
                    company,
                    demo,
                    creator,
                    assignee,
                    conversation,
                    ticket_at,
                )
                counts["tickets_created"] += int(created)

            counts["documents_created"] += _seed_knowledge_documents(
                session, company
            )

            session.commit()
        except Exception:
            session.rollback()
            raise

    return counts


def main() -> None:
    counts = seed()
    print("CloudDesk demo seed complete.")
    for name, value in counts.items():
        print(f"  {name}: {value}")
    print("Demo login: demo.owner@clouddesk.test (password from SEED_DEMO_PASSWORD or the documented local default).")


if __name__ == "__main__":
    main()
