"""WordPress-style admin: a plain-language menu, badges for new work, and a dashboard home."""

from django.contrib import admin
from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext_lazy as _

# (section name, icon, slug, [(app_label, model_name, friendly name), ...])
# Registered models missing here still appear, under "Other", so nothing is ever hidden.
MENU = [
    (
        _("Inbox"),
        "inbox",
        "inbox",
        [
            ("leads", "quoterequest", _("Quote requests")),
            ("leads", "templateinquiry", _("Ready-made enquiries")),
        ],
    ),
    (
        _("Sales"),
        "card",
        "sales",
        [
            ("pricing", "order", _("Orders")),
            ("pricing", "paymentrequest", _("Payment requests")),
            ("pricing", "package", _("Packages")),
        ],
    ),
    (
        _("Our Work"),
        "briefcase",
        "work",
        [
            ("portfolio", "project", _("Projects")),
            ("portfolio", "projectcategory", _("Project categories")),
            ("readymade", "websitetemplate", _("Ready-made websites")),
            ("readymade", "templateindustry", _("Industries")),
        ],
    ),
    (
        _("Services"),
        "sparkles",
        "services",
        [
            ("services", "service", _("Services")),
            ("services", "servicegroup", _("Service groups")),
        ],
    ),
    (
        _("Pages"),
        "document",
        "pages",
        [
            ("core", "herobusiness", _("Home: business types")),
            ("core", "aboutpage", _("About page")),
            ("core", "teammember", _("Team")),
            ("core", "processstep", _("Process steps")),
            ("core", "trustpromise", _("Promises")),
            ("core", "faq", _("FAQ")),
            ("core", "legalpage", _("Legal pages")),
        ],
    ),
    (
        _("Settings"),
        "cog",
        "settings",
        [
            ("core", "sitesettings", _("Site settings")),
            ("auth", "user", _("Users")),
            ("auth", "group", _("Groups")),
            ("pricing", "paypalwebhookevent", _("PayPal log")),
        ],
    ),
]


def _badges(request):
    """Counts shown next to menu sections, like WordPress's "Comments 3"."""
    from apps.leads.models import LeadStatus, QuoteRequest, TemplateInquiry
    from apps.pricing.models import Order

    user = request.user
    badges = {}
    if user.has_perm("leads.view_quoterequest") or user.has_perm("leads.view_templateinquiry"):
        badges["inbox"] = (
            QuoteRequest.objects.filter(status=LeadStatus.NEW).count()
            + TemplateInquiry.objects.filter(status=LeadStatus.NEW).count()
        )
    if user.has_perm("pricing.view_order"):
        badges["sales"] = Order.objects.filter(status=Order.Status.PENDING_VERIFICATION).count()
    return badges


class WebmorisAdminSite(admin.AdminSite):
    site_header = "Webmoris"
    site_title = _("Webmoris admin")
    index_title = _("Dashboard")

    def get_app_list(self, request, app_label=None):
        # App pages (/<admin>/leads/) keep Django's grouping by app.
        if app_label:
            return super().get_app_list(request, app_label)

        found = {}
        for app in self._build_app_dict(request).values():
            for model in app["models"]:
                found[(app["app_label"], model["object_name"].lower())] = model

        badges = _badges(request) if found else {}
        sections = []
        for name, icon, slug, entries in MENU:
            models = []
            for app_label_, model_name, friendly in entries:
                model = found.pop((app_label_, model_name), None)
                if model:
                    models.append({**model, "name": friendly})
            if models:
                sections.append(self._section(request, name, icon, slug, models, badges.get(slug)))
        if found:
            leftovers = sorted(found.values(), key=lambda m: str(m["name"]))
            sections.append(self._section(request, _("Other"), "squares", "other", leftovers, None))
        return sections

    def _section(self, request, name, icon, slug, models, badge):
        for model in models:
            model["is_current"] = bool(model["admin_url"]) and request.path.startswith(
                model["admin_url"]
            )
        return {
            "name": name,
            "icon": icon,
            "app_label": slug,
            "app_url": models[0]["admin_url"] or models[0]["add_url"],
            "has_module_perms": True,
            "models": models,
            "badge": badge or 0,
            "is_current": any(m["is_current"] for m in models),
        }

    def index(self, request, extra_context=None):
        from .dashboard import dashboard_context

        return super().index(request, {**dashboard_context(request), **(extra_context or {})})


def admin_url(name, *args):
    """Reverse an admin URL, or "" when the model isn't registered."""
    try:
        return reverse(f"admin:{name}", args=args)
    except NoReverseMatch:
        return ""
