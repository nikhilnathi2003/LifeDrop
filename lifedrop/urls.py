from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.decorators.csrf import ensure_csrf_cookie
from graphene_django.views import GraphQLView

from donors.views import LifeDropLoginView

urlpatterns = [
    path("admin/", admin.site.urls),

    # Nikhil: login / logout / password reset (Django auth views)
    path("login/", LifeDropLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password-change/",
         auth_views.PasswordChangeView.as_view(template_name="registration/password_change_form.html"),
         name="password_change"),
    path("password-change/done/",
         auth_views.PasswordChangeDoneView.as_view(template_name="registration/password_change_done.html"),
         name="password_change_done"),
    path("password-reset/",
         auth_views.PasswordResetView.as_view(template_name="registration/password_reset_form.html"),
         name="password_reset"),
    path("password-reset/done/",
         auth_views.PasswordResetDoneView.as_view(template_name="registration/password_reset_done.html"),
         name="password_reset_done"),
    path("reset/<uidb64>/<token>/",
         auth_views.PasswordResetConfirmView.as_view(template_name="registration/password_reset_confirm.html"),
         name="password_reset_confirm"),
    path("reset/done/",
         auth_views.PasswordResetCompleteView.as_view(template_name="registration/password_reset_complete.html"),
         name="password_reset_complete"),

    # JSON API — its own URL namespace "api" (Lab 6/8 url namespacing: {% url 'api:requests' %})
    path("api/", include("donors.api_urls")),
    # DRF's browsable-API login/logout links
    path("api-auth/", include("rest_framework.urls")),
    # Week 7: GraphQL endpoint with the GraphiQL explorer (Charan, donors/schema.py).
    # CSRF stays on; ensure_csrf_cookie gives GraphiQL the token it sends back.
    path("graphql/", ensure_csrf_cookie(GraphQLView.as_view(graphiql=True)), name="graphql"),

    path("", include("donors.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
