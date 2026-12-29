from django.urls import path,include
from rest_framework.routers import DefaultRouter
from market import views
router=DefaultRouter()
router.register('sessions',views.SessionViewSet,basename='session')
urlpatterns=[path('api/health/',views.health),
 path('api/auth/config/',views.AuthConfig.as_view()),
 path('api/auth/github/start/',views.GithubStart.as_view()),
 path('api/auth/github/callback/',views.GithubCallback.as_view()),
 path('api/auth/refresh/',views.Refresh.as_view()),
 path('api/auth/logout/',views.Logout.as_view()),
 path('api/profile/',views.Profile.as_view()),
 path('api/profile/become-creator/',views.BecomeCreator.as_view()),
 path('api/bookings/',views.MyBookings.as_view()),
 path('api/creator/bookings/',views.CreatorBookings.as_view()),
 path('api/uploads/',views.Upload.as_view()),
 path('api/payments/verify/',views.VerifyPayment.as_view()),
 path('api/payments/webhook/',views.RazorpayWebhook.as_view()),
 path('api/',include(router.urls))]
