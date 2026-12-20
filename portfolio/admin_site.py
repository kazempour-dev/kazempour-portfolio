from django.contrib.admin import AdminSite
from django.utils.translation import gettext as _


class PortfolioAdminSite(AdminSite):
    """Group the models by what the owner wants to do, not alphabetically."""

    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        if app_label is not None:
            return app_list
        apps = {app["app_label"]: app for app in app_list}
        portfolio = apps.pop("portfolio", None)
        groups = []
        if portfolio:
            models = {model["object_name"]: model for model in portfolio["models"]}
            for name, keys in (
                (_("Site content"), ("Profile", "Project", "ContentBlock", "Skill", "ContactLink")),
                (_("Files and appearance"), ("MediaAsset", "SiteSettings")),
                (_("Visitors"), ("PageView",)),
            ):
                members = [models.pop(key) for key in keys if key in models]
                if members:
                    groups.append({**portfolio, "name": name, "models": members})
            if models:
                groups.append({**portfolio, "models": list(models.values())})
        return groups + list(apps.values())
