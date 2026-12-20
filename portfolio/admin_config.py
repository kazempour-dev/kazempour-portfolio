from django.contrib.admin.apps import AdminConfig


class PortfolioAdminConfig(AdminConfig):
    default_site = "portfolio.admin_site.PortfolioAdminSite"
