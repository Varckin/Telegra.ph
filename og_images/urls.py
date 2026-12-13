from django.urls import path
from og_images.views import PostCoverView


urlpatterns = [
    path("<slug:slug>.png", PostCoverView.as_view(), name="post_og"),
]
