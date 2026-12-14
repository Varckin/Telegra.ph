import json
from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.views import View

from posts.constants import CONSTANTS
from posts.forms import PostForm
from posts.models import Post
from posts.services import (get_author_from_cookie, rate_limit_request,
                            safe_redirect_path, safe_markdown,
                            set_author_cookie, set_locale_cookie,
                            get_or_create_author_from_cookie)


def translate_message(request: HttpRequest, key: str, fallback: str) -> str:
    """Translate a message key with the request translator and a fallback."""
    translator = getattr(request, "translator", None)
    if translator is not None:
        try:
            return translator.t(key)
        except Exception:
            return fallback
    return fallback

def rate_limited_response(request: HttpRequest, retry_after: int = 0) -> JsonResponse:
    """Build the JSON error response returned when a rate limit trips."""
    response = JsonResponse(
        {
            "error": translate_message(
                request,
                "post.rate_limited",
                "Too many requests. Please try again later."
            )
        },
        status=429
    )
    if retry_after > 0:
        response["Retry-After"] = str(retry_after)
    return response

def rate_limited_page_response(request: HttpRequest, retry_after: int = 0) -> HttpResponse:
    """Build the plain text response returned when a GET rate limit trips."""
    response = HttpResponse(
        translate_message(
            request,
            "post.rate_limited",
            "Too many requests. Please try again later."
        ),
        status=429,
        content_type="text/plain"
    )
    if retry_after > 0:
        response["Retry-After"] = str(retry_after)
    return response

def author_json_ld(post: Post) -> str | None:
    """Build script-safe schema.org structured data exposing the public author."""
    if not post.author_name:
        return None
    author = {"@type": "Person", "name": post.author_name}
    if post.author_url:
        author["url"] = post.author_url
    payload = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": post.title,
        "author": author,
    }
    return (
        json.dumps(payload, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )

class CreatePostView(View):
    """Creates posts submitted by anonymous authors."""

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render the post creation page."""
        form = PostForm()

        return render(request, "posts/create.html", {"form": form})

    def post(self, request: HttpRequest) -> JsonResponse:
        """Persist a validated post and bind it to the cookie author."""
        if rate_limit_request(
            request,
            "post_create",
            CONSTANTS.RATE_LIMIT_CREATE_MAX,
            CONSTANTS.RATE_LIMIT_WINDOW_SECONDS
        ):
            return rate_limited_response(request, CONSTANTS.RATE_LIMIT_WINDOW_SECONDS)

        form = PostForm(request.POST)

        if not form.is_valid():
            return JsonResponse(
                {"error": translate_message(request, "post.invalid_form", "Invalid form.")},
                status=400
            )

        author, _ = get_or_create_author_from_cookie(request)

        post: Post = form.save(commit=False)
        post.author = author
        post.save()

        response = JsonResponse({"redirect_url": post.get_absolute_url()})
        set_author_cookie(response, author)

        return response

class PostDetailView(View):
    """Serves a single post and applies edits from its cookie author."""

    def get(self, request: HttpRequest, slug: str) -> HttpResponse:
        """Render the post page with optional author structured data."""
        if rate_limit_request(
            request,
            "post_view",
            CONSTANTS.RATE_LIMIT_VIEW_MAX,
            CONSTANTS.RATE_LIMIT_WINDOW_SECONDS
        ):
            return rate_limited_page_response(request, CONSTANTS.RATE_LIMIT_WINDOW_SECONDS)

        post = get_object_or_404(Post, slug=slug)
        author = get_author_from_cookie(request)

        can_edit = (author is not None and author.pk == post.author.pk)
        html_content = safe_markdown(post.content)

        return render(request, "posts/detail.html", {"post": post,
                                                     "html_content": html_content,
                                                     "can_edit": can_edit,
                                                     "json_ld": author_json_ld(post)
                                                     })

    def post(self, request: HttpRequest, slug: str) -> JsonResponse:
        """Apply a validated edit and return the refreshed post data."""
        post = get_object_or_404(Post, slug=slug)
        author = get_author_from_cookie(request)

        if not author or author.pk != post.author.pk:
            return JsonResponse(
                {"error": translate_message(request, "post.permission_denied", "Permission denied.")},
                status=403
            )

        if rate_limit_request(
            request,
            f"post_edit:{post.pk}",
            CONSTANTS.RATE_LIMIT_EDIT_MAX,
            CONSTANTS.RATE_LIMIT_WINDOW_SECONDS
        ):
            return rate_limited_response(request, CONSTANTS.RATE_LIMIT_WINDOW_SECONDS)

        form = PostForm(request.POST, instance=post)

        if not form.is_valid():
            return JsonResponse(
                {"error": translate_message(request, "post.validation_error", "Validation error.")},
                status=400
            )

        form.save()
        new_html = safe_markdown(post.content)

        return JsonResponse(
            {
                "success": True,
                "new_content": new_html,
                "updated_at": post.updated_at.isoformat(),
                "public_author": post.public_author,
                "author_name": post.author_name,
                "author_url": post.author_url,
            }
        )

def set_language(request: HttpRequest) -> HttpResponse:
    """Persist the chosen locale in a cookie."""
    if request.method == 'POST':
        locale = request.POST.get('locale')
        if locale in settings.LOCALE_AVAILABLE:
            response = redirect(safe_redirect_path(request))
            set_locale_cookie(response, locale)
            return response
    return redirect('post_create')
