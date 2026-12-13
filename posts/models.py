import secrets, re
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models
from django.urls import reverse


AUTHOR_LINK_RE = re.compile(r"^\[([^\]]*)\]\((.*)\)$")

def parse_public_author(value: str) -> tuple[str, str]:
    """Split the single author field into a display name and an optional link."""
    raw = (value or "").strip()
    if not raw:
        return "", ""
    match = AUTHOR_LINK_RE.match(raw)
    if not match:
        return raw, ""
    name = match.group(1).strip()
    url = match.group(2).strip()
    if not name or not url:
        return "", ""
    return name, url

def validate_public_author(value: str) -> None:
    """Validate the author field: a plain name or a markdown link with http(s)."""
    if not (value or "").strip():
        return
    name, url = parse_public_author(value)
    if not name:
        raise ValidationError(
            "Use a plain name or the [Name](https://link) markdown form."
        )
    if len(name) > 128:
        raise ValidationError("Author name is limited to 128 characters.")
    if url and not url.lower().startswith(("http://", "https://")):
        raise ValidationError("Author link must start with http:// or https://.")

class Author(models.Model):
    """Technical author identified by a signed cookie token."""

    token = models.CharField(max_length=48, unique=True, editable=False)
    ip_address = models.GenericIPAddressField()
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs) -> None:
        """Generate the secret token on first save."""
        if not self.token:
            self.token = secrets.token_urlsafe(32)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        """Return the admin-friendly representation of the author."""
        return f"Author {self.token}"

class Post(models.Model):
    """A published note with an optional public author byline."""

    title = models.CharField(max_length=255)
    content = models.TextField(validators=[MaxLengthValidator(600000)])
    slug = models.SlugField(max_length=16, unique=True, blank=True)
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="posts")
    public_author = models.CharField(max_length=512, blank=True,
        validators=[validate_public_author],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """Model metadata."""

        ordering = ["-created_at"]

    def save(self, *args, **kwargs) -> None:
        """Generate the public slug on first save."""
        if not self.slug:
            self.slug = secrets.token_urlsafe(8)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        """Return the canonical detail URL of the post."""
        return reverse("post_detail", args=[self.slug])

    @property
    def author_name(self) -> str:
        """Return the public author display name parsed from the byline."""
        name, _ = parse_public_author(self.public_author)
        return name

    @property
    def author_url(self) -> str:
        """Return the safe http(s) author link parsed from the byline."""
        _, url = parse_public_author(self.public_author)
        if url.lower().startswith(("http://", "https://")):
            return url
        return ""

    def __str__(self) -> str:
        """Return the post title."""
        return self.title
