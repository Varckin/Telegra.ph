import re

from django import forms
from posts.constants import CONSTANTS
from posts.models import AUTHOR_LINK_RE, Post


class PostForm(forms.ModelForm):
    """Create and edit form for posts including the optional author byline."""

    content = forms.CharField(
        strip=False,
        widget=forms.Textarea(
            attrs={
                "class": "telegraph-textarea",
                "placeholder": "Your story...",
                "rows": 12,
            }
        ),
    )

    class Meta:
        """Form metadata."""

        model = Post
        fields = ["title", "content", "public_author"]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "telegraph-input",
                    "placeholder": "Title",
                    "autofocus": True,
                }
            ),
        }

    def clean_title(self) -> str:
        """Validate the title length against the configured constant."""
        title = self.cleaned_data.get("title")
        if title and len(title) > CONSTANTS.MAX_LEN_TITLE:
            raise forms.ValidationError(
                "Title is too long."
            )

        return title

    def clean_content(self) -> str:
        """Validate the content length against the configured constant."""
        content = self.cleaned_data.get("content")
        if content and len(content) > CONSTANTS.MAX_LEN_CONTENT:
            raise forms.ValidationError(
                f"Content is too long. Maximum {CONSTANTS.MAX_LEN_CONTENT} characters."
            )

        return content

    def clean_public_author(self) -> str:
        """Normalize the author field and default scheme-less links to https."""
        value = (self.cleaned_data.get("public_author") or "").strip()
        if not value:
            return ""
        match = AUTHOR_LINK_RE.match(value)
        if match:
            name, url = match.group(1).strip(), match.group(2).strip()
            if url and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url):
                value = f"[{name}](https://{url})"
        return value
