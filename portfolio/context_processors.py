from .models import ContactLink, SiteSettings


def site_settings(request):
    return {"site_settings": SiteSettings.objects.first(), "has_contacts": ContactLink.objects.filter(is_visible=True).exists()}
