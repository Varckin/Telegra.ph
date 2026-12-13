from django.contrib import admin
from posts.models import Author, Post


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    """Admin view of technical cookie authors."""

    list_display = ('id', 'token', 'created_at')
    search_fields = ('token',)

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """Admin view of posts including the optional author byline."""

    list_display = ('title', 'slug', 'author', 'public_author', 'created_at', 'updated_at')
    search_fields = ('title', 'slug', 'public_author')
    prepopulated_fields = {'slug': ('title',)}
