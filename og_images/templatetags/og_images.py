from django import template
from django.urls import reverse
from django.http import HttpRequest


register = template.Library()

@register.simple_tag
def og_image_url(request: HttpRequest, slug: str) -> str:
    """Return the absolute URL of the generated OG cover for a post slug."""
    return request.build_absolute_uri(reverse("post_og", args=[slug]))
