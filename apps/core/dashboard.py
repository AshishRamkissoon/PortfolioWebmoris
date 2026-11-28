"""Data for the admin dashboard (the admin home page)."""

from django.utils.translation import gettext as _

from .admin_site import admin_url


def _can(user, *perms):
    return all(user.has_perm(p) for p in perms)


def dashboard_context(request):
    from apps.leads.models import LeadStatus, QuoteRequest, TemplateInquiry
    from apps.portfolio.models import Project
    from apps.pricing.models import Order, Package
    from apps.readymade.models import WebsiteTemplate
    from apps.services.models import Service

    from .models import FAQ, TeamMember

    user = request.user
    see_quotes = _can(user, "leads.view_quoterequest")
    see_inquiries = _can(user, "leads.view_templateinquiry")

    # Needs your attention
    attention = []
    if see_quotes:
        count = QuoteRequest.objects.filter(status=LeadStatus.NEW).count()
        attention.append(
            {
                "count": count,
                "label": _("new quote requests"),
                "url": admin_url("leads_quoterequest_changelist") + "?status__exact=new",
            }
        )
    if see_inquiries:
        count = TemplateInquiry.objects.filter(status=LeadStatus.NEW).count()
        attention.append(
            {
                "count": count,
                "label": _("new ready-made enquiries"),
                "url": admin_url("leads_templateinquiry_changelist") + "?status__exact=new",
            }
        )
    if _can(user, "pricing.view_order"):
        count = Order.objects.filter(status=Order.Status.PENDING_VERIFICATION).count()
        attention.append(
            {
                "count": count,
                "label": _("Juice or bank payments to verify"),
                "url": admin_url("pricing_order_changelist")
                + "?status__exact=pending_verification",
            }
        )
    attention = [item for item in attention if item["count"]]

    # Latest enquiries from both forms, newest first.
    latest = []
    if see_quotes:
        for lead in QuoteRequest.objects.order_by("-created_at")[:6]:
            latest.append((lead, _("Quote request"), "leads_quoterequest_change"))
    if see_inquiries:
        for lead in TemplateInquiry.objects.order_by("-created_at")[:6]:
            latest.append((lead, lead.template_name, "leads_templateinquiry_change"))
    latest.sort(key=lambda item: item[0].created_at, reverse=True)
    latest_leads = [
        {
            "name": lead.name,
            "kind": kind,
            "status": lead.get_status_display(),
            "is_new": lead.status == LeadStatus.NEW,
            "created_at": lead.created_at,
            "url": admin_url(url_name, lead.pk),
        }
        for lead, kind, url_name in latest[:6]
    ]

    # Quick actions (only what this user may do)
    actions = []
    for perm, url_name, label, icon in [
        (
            "core.change_sitesettings",
            "core_sitesettings_changelist",
            _("Edit site settings"),
            "cog",
        ),
        ("portfolio.add_project", "portfolio_project_add", _("Add a project"), "plus"),
        (
            "readymade.add_websitetemplate",
            "readymade_websitetemplate_add",
            _("Add a ready-made website"),
            "plus",
        ),
        ("services.add_service", "services_service_add", _("Add a service"), "plus"),
        ("core.add_faq", "core_faq_add", _("Add a question to the FAQ"), "plus"),
        ("core.change_aboutpage", "core_aboutpage_changelist", _("Edit the About page"), "pencil"),
    ]:
        url = admin_url(url_name)
        if url and _can(user, perm):
            actions.append({"label": label, "url": url, "icon": icon})

    # At a glance: (label, shown on the site, total, list url)
    glance = []
    for perm, model, label, url_name, live in [
        ("portfolio.view_project", Project, _("Projects"), "portfolio_project_changelist", "pub"),
        (
            "readymade.view_websitetemplate",
            WebsiteTemplate,
            _("Ready-made websites"),
            "readymade_websitetemplate_changelist",
            "pub",
        ),
        ("services.view_service", Service, _("Services"), "services_service_changelist", "pub"),
        ("pricing.view_package", Package, _("Packages"), "pricing_package_changelist", "pub"),
        (
            "core.view_teammember",
            TeamMember,
            _("Team members"),
            "core_teammember_changelist",
            "act",
        ),
        ("core.view_faq", FAQ, _("FAQ questions"), "core_faq_changelist", "act"),
    ]:
        if not _can(user, perm):
            continue
        field = "is_published" if live == "pub" else "is_active"
        glance.append(
            {
                "label": label,
                "live": model.objects.filter(**{field: True}).count(),
                "total": model.objects.count(),
                "url": admin_url(url_name),
            }
        )

    return {
        "attention": attention,
        "latest_leads": latest_leads,
        "quick_actions": actions,
        "glance": glance,
        "can_see_leads": see_quotes or see_inquiries,
    }
