from django.http import HttpResponse, HttpRequest
from django.views import View
from django.shortcuts import get_object_or_404
from posts.constants import CONSTANTS
from posts.models import Post
from posts.services import rate_limit_request
from posts.views import rate_limited_page_response
from pdf_generator.generator import post_to_pdf


class DownloadPostPDFView(View):
    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        if rate_limit_request(
            request,
            "post_pdf",
            CONSTANTS.RATE_LIMIT_PDF_MAX,
            CONSTANTS.RATE_LIMIT_WINDOW_SECONDS
        ):
            return rate_limited_page_response(request, CONSTANTS.RATE_LIMIT_WINDOW_SECONDS)

        post = get_object_or_404(Post, slug=slug)
        pdf_bytes: bytes = post_to_pdf(post, request=request)

        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{post.slug}.pdf"'
        return response
