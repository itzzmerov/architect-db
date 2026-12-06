from django.urls import path
from .views import (
    RegisterView, 
    LoginView,
    CurrentUserView, 
    ForgotPasswordView, 
    VerifyOTPView, 
    ResetPasswordView,
    ProfileView,
    ProfilePictureUploadView,
    VerificationDocumentUploadView,
    FeedbackCreateView, 
    AdminFeedbackListView,
    FeedbackResolveView
)
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    # Authentication
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'), 
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('me/', CurrentUserView.as_view(), name='current_user'),
    
    # Password Reset
    path('forgot-password/', ForgotPasswordView.as_view(), name='forgot_password'),
    path('verify-otp/', VerifyOTPView.as_view(), name='verify_otp'),
    path('reset-password/', ResetPasswordView.as_view(), name='reset_password'),
    
    # Profile
    path('profile/', ProfileView.as_view(), name='profile'),
    path('profile/picture/', ProfilePictureUploadView.as_view(), name='profile_picture_upload'),
    
    # Verification Documents
    path('upload-document/', VerificationDocumentUploadView.as_view(), name='upload_document'),

    # Feedbacks
    path('feedback/', FeedbackCreateView.as_view(), name='feedback-create'),
    path('admin/feedback/', AdminFeedbackListView.as_view(), name='admin-feedback-list'),
    path('admin/feedback/<int:feedback_id>/resolve/', FeedbackResolveView.as_view(), name='admin-feedback-resolve'), # 🔧 NEW
]