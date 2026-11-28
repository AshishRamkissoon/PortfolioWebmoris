"""Phase 19: WordPress-style admin (menu, dashboard, theme)."""

import pytest
from django.conf import settings
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.core.admin_site import MENU, WebmorisAdminSite
from apps.leads.models import QuoteRequest, TemplateInquiry
from apps.pricing.models import Order
from apps.pricing.tests.test_pricing import make_order

pytestmark = pytest.mark.django_db

INDEX = f"/{settings.ADMIN_URL}"


def make_quote(**kwargs):
    defaults = {
        "name": "Jane Client",
        "email": "jane@example.com",
        "message": "Hi",
        "project_type": "website",
        "budget": "unsure",
        "timeline": "flexible",
    }
    return QuoteRequest.objects.create(**{**defaults, **kwargs})


def menu(response):
    return response.context["available_apps"]


def test_admin_site_is_the_webmoris_site():
    assert isinstance(admin.site, WebmorisAdminSite)


def test_every_registered_model_is_in_the_menu_once(admin_client):
    sections = menu(admin_client.get(INDEX))
    urls = [m["admin_url"] for section in sections for m in section["models"]]
    assert len(urls) == len(set(urls)) == len(admin.site._registry)
    # Nothing is left over: every model has a plain-language home.
    assert "other" not in [s["app_label"] for s in sections]
    assert [s["name"] for s in sections] == [str(name) for name, *_ in MENU]


def test_unlisted_models_land_in_other(admin_client, monkeypatch):
    monkeypatch.setattr("apps.core.admin_site.MENU", MENU[1:])
    sections = menu(admin_client.get(INDEX))
    assert sections[-1]["app_label"] == "other"
    assert {m["object_name"] for m in sections[-1]["models"]} == {"QuoteRequest", "TemplateInquiry"}


def test_sidebar_marks_current_section_and_page(admin_client):
    response = admin_client.get(f"{INDEX}core/faq/")
    current = [s for s in menu(response) if s["is_current"]]
    assert [s["app_label"] for s in current] == ["pages"]
    content = response.content.decode()
    assert 'class="wm-section is-current"' in content
    assert f'<a href="{INDEX}core/faq/" aria-current="page">FAQ</a>' in content


def test_dashboard_attention_badges_and_latest_enquiries(admin_client):
    make_quote(name="Jane Client")
    make_quote(name="Old Client", status="won")
    TemplateInquiry.objects.create(
        name="Sam Owner", email="s@example.com", message="Hi", template_name="Lagon Bistro"
    )
    make_order(payment_method=Order.Method.JUICE, status=Order.Status.PENDING_VERIFICATION)

    response = admin_client.get(INDEX)
    content = response.content.decode()
    sections = {s["app_label"]: s for s in menu(response)}
    assert sections["inbox"]["badge"] == 2  # two new leads; the won one doesn't count
    assert sections["sales"]["badge"] == 1
    assert [a["count"] for a in response.context["attention"]] == [1, 1, 1]
    assert "?status__exact=pending_verification" in content
    for text in ["Jane Client", "Sam Owner", "Lagon Bistro", "Old Client", "Needs your attention"]:
        assert text in content, text
    assert "All caught up" not in content


def test_dashboard_when_nothing_is_waiting(admin_client):
    content = admin_client.get(INDEX).content.decode()
    assert "All caught up" in content
    assert "No enquiries yet" in content
    assert 'class="wm-badge"' not in content
    # Quick actions and the at-a-glance counts link into the admin.
    assert reverse("admin:portfolio_project_add") in content
    assert reverse("admin:core_faq_add") in content
    assert "At a glance" in content


def test_theme_top_bar_and_no_dark_mode(admin_client):
    content = admin_client.get(INDEX).content.decode()
    assert "admin-theme/webmoris-admin.css" in content
    assert "admin/js/theme.js" not in content  # one light theme, like WordPress
    assert 'class="wm-visit" href="/" target="_blank" rel="noopener noreferrer"' in content
    assert "Log out" in content
    assert 'id="wm-menu-toggle"' in content  # phone menu works without JavaScript


def test_list_titles_use_plain_names(admin_client):
    content = admin_client.get(f"{INDEX}leads/templateinquiry/").content.decode()
    assert "<h1>Ready-made enquiries</h1>" in content
    assert "<h1>Select template enquiry to change</h1>" not in content


def test_every_admin_list_and_add_page_renders(admin_client):
    for model in admin.site._registry:
        opts = model._meta
        prefix = f"admin:{opts.app_label}_{opts.model_name}"
        changelist = admin_client.get(reverse(f"{prefix}_changelist"))
        assert changelist.status_code in (200, 302), opts.label  # singletons redirect to the form
        add = admin_client.get(reverse(f"{prefix}_add"))
        assert add.status_code in (200, 403), opts.label  # some models are read-only


def test_login_page_is_themed(client):
    content = client.get(f"{INDEX}login/").content.decode()
    assert "admin-theme/webmoris-admin.css" in content
    assert 'class="wm-logo"' in content
    assert "wm-visit" not in content


def make_staff(username):
    return get_user_model().objects.create_user(
        username, password="x-very-long-pass-1", is_staff=True
    )


def test_staff_only_see_what_they_may_use(client):
    user = make_staff("editor")
    user.user_permissions.add(
        Permission.objects.get(codename="view_faq", content_type__app_label="core"),
        Permission.objects.get(codename="add_faq", content_type__app_label="core"),
    )
    make_quote()
    client.force_login(user)
    response = client.get(INDEX)
    sections = menu(response)
    assert [s["app_label"] for s in sections] == ["pages"]
    content = response.content.decode()
    assert "Jane Client" not in content  # no leads without permission
    assert "Latest enquiries" not in content
    assert reverse("admin:core_faq_add") in content
    assert reverse("admin:portfolio_project_add") not in content


def test_singleton_pages_need_the_add_permission(client):
    """Site settings / About page: staff without permission can't create them."""
    user = make_staff("viewer")
    client.force_login(user)
    assert client.get(reverse("admin:core_sitesettings_add")).status_code == 403
    assert client.get(reverse("admin:core_aboutpage_add")).status_code == 403
