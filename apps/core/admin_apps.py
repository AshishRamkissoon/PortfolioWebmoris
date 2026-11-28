from django.contrib.admin.apps import AdminConfig


class WebmorisAdminConfig(AdminConfig):
    """Replaces django.contrib.admin so admin.site is the WordPress-style Webmoris site."""

    default_site = "apps.core.admin_site.WebmorisAdminSite"
