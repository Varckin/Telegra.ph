from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.views import View

from og_images.config import OG_CACHE_CONTROL
from og_images.generator import cover_png_bytes
from posts.constants import CONSTANTS
from posts.models import Post
from posts.services import rate_limit_request
from posts.views import rate_limited_page_response


class PostCoverView(View):
    """Serves the generated OG cover PNG for a single post."""

    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        """Render the cover in memory per request and answer 304 on matching ETags."""
        if rate_limit_request(
            request,
            "post_cover",
            CONSTANTS.RATE_LIMIT_COVER_MAX,
            CONSTANTS.RATE_LIMIT_WINDOW_SECONDS
        ):
            return rate_limited_page_response(request, CONSTANTS.RATE_LIMIT_WINDOW_SECONDS)

        post = get_object_or_404(Post, slug=slug)
        etag = f'"{post.slug}-{post.updated_at.timestamp():.6f}"'
        if request.headers.get("If-None-Match") == etag:
            response = HttpResponse(status=304)
        else:
            response = HttpResponse(
                cover_png_bytes(post.title, author_name=post.author_name or None),
                content_type="image/png",
            )
            response["Cache-Control"] = OG_CACHE_CONTROL
        response["ETag"] = etag
        return response
