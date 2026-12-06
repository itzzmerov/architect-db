from rest_framework import generics, permissions, status, parsers
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import UserRegistrationSerializer, UserSerializer, ForgotPasswordSerializer, VerifyOTPSerializer, ResetPasswordSerializer, UserProfileUpdateSerializer, FeedbackSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from .models import CustomUser, Feedback
import cloudinary
import cloudinary.uploader
from django.conf import settings
from projects.models import Notification

def get_tokens_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    }

class RegisterView(generics.CreateAPIView):
    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = get_tokens_for_user(user)
        
        # 🔧 NEW: Notify all admins about the new pending registration
        # Notify all admin users about the new pending account
        admin_users = CustomUser.objects.filter(role='admin')
        for admin in admin_users:
            Notification.objects.create(
                user=admin,
                message=f"New {user.get_role_display()} account created by {user.first_name} {user.last_name} and is pending verification."
            )
        
        return Response({
            "user": UserSerializer(user).data,
            "tokens": tokens,
            "message": "Registration successful. Your account is pending verification by admin."
        }, status=status.HTTP_201_CREATED)

class CurrentUserView(generics.RetrieveAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

class VerificationDocumentUploadView(APIView):
    """Upload verification documents (IDs, licenses) to Cloudinary"""
    permission_classes = [permissions.AllowAny]  # Allow during registration
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    
    def post(self, request):
        if 'document' not in request.FILES:
            return Response(
                {'error': 'No file uploaded'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        document_type = request.data.get('document_type', 'verification')
        
        try:
            # Upload to Cloudinary with appropriate folder based on document type
            folder_map = {
                'gov_id': 'architect/verification/gov_ids',
                'selfie': 'architect/verification/selfies',
                'prc_license': 'architect/verification/prc_licenses',
                'certificate': 'architect/verification/certificates',
            }
            
            folder = folder_map.get(document_type, 'architect/verification/documents')
            
            upload_result = cloudinary.uploader.upload(
                request.FILES['document'],
                folder=folder,
                resource_type='auto',
                transformation=[
                    {'quality': 'auto:good'},
                    {'fetch_format': 'auto'}
                ]
            )
            
            return Response({
                'message': 'Document uploaded successfully',
                'url': upload_result['secure_url'],
                'public_id': upload_result['public_id']
            })
            
        except Exception as e:
            return Response(
                {'error': f'Upload failed: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
class ForgotPasswordView(generics.GenericAPIView):
    serializer_class = ForgotPasswordSerializer
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"message": "OTP sent successfully."}, status=status.HTTP_200_OK)

class VerifyOTPView(generics.GenericAPIView):
    serializer_class = VerifyOTPSerializer
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"message": "OTP verified successfully."}, status=status.HTTP_200_OK)

class ResetPasswordView(generics.GenericAPIView):
    serializer_class = ResetPasswordSerializer
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"message": "Password reset successfully."}, status=status.HTTP_200_OK)

class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Get current user's profile"""
        serializer = UserProfileUpdateSerializer(request.user)
        return Response(serializer.data)
    
    def put(self, request):
        """Update user's profile"""
        serializer = UserProfileUpdateSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ProfilePictureUploadView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser]
    
    def post(self, request):
        """Upload profile picture to Cloudinary"""
        if 'profile_picture' not in request.FILES:
            return Response(
                {'error': 'No file uploaded'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            upload_result = cloudinary.uploader.upload(
                request.FILES['profile_picture'],
                folder='architect/profile_pictures',
                transformation=[
                    {'width': 400, 'height': 400, 'crop': 'thumb', 'gravity': 'face'}
                ]
            )
            
            user = request.user
            user.profile_picture = upload_result['secure_url']
            user.save()
            
            return Response({
                'message': 'Profile picture updated successfully',
                'profile_picture': upload_result['secure_url']
            })
            
        except Exception as e:
            return Response(
                {'error': f'Upload failed: {str(e)}'}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        if not username or not password:
            return Response(
                {'error': 'Please provide both username and password'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Authenticate user
        user = authenticate(username=username, password=password)
        
        if user is None:
            # Check if user exists but password is wrong
            if CustomUser.objects.filter(username=username).exists():
                return Response(
                    {
                        'error': 'invalid_credentials',
                        'message': 'Incorrect password. Please try again.'
                    },
                    status=status.HTTP_401_UNAUTHORIZED
                )
            else:
                return Response(
                    {
                        'error': 'invalid_credentials',
                        'message': 'Account not found. Please check your username or register a new account.'
                    },
                    status=status.HTTP_401_UNAUTHORIZED
                )
        
        # Check account status
        if user.status == 'pending':
            return Response(
                {
                    'error': 'pending_verification',
                    'message': 'Your account is pending verification. Please wait for admin approval.'
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        elif user.status == 'rejected':
            dob_formatted = user.date_of_birth.strftime('%Y-%m-%d') if user.date_of_birth else None
            return Response(
                {
                    'error': 'rejected',
                    'message': 'Your registration was rejected.',
                    'rejection_reason': user.rejection_reason or 'No reason provided',
                    'user_data': {
                        'first_name': user.first_name,
                        'middle_name': user.middle_name,
                        'last_name': user.last_name,
                        'suffix': user.suffix,
                        'date_of_birth': dob_formatted,
                        'sex': user.sex,
                        'email': user.email,
                        'phone_number': user.phone_number,
                        'role': user.role,
                        'region': user.region,
                        'province': user.province,
                        'city': user.city,
                        'barangay': user.barangay,
                        'street_address': user.street_address,
                        'zip_code': user.zip_code,
                        'username': user.username,
                    }
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        elif user.status == 'suspended':
            return Response(
                {
                    'error': 'suspended',
                    'message': 'Your account has been suspended.',
                    'suspension_reason': user.rejection_reason or 'Violation of terms and conditions'
                },
                status=status.HTTP_403_FORBIDDEN
            )
        
        elif user.status == 'verified':
            # Generate tokens
            refresh = RefreshToken.for_user(user)
            return Response({
                'user': UserSerializer(user).data,
                'tokens': {
                    'refresh': str(refresh),
                    'access': str(refresh.access_token),
                },
                'message': 'Login successful'
            })

class FeedbackCreateView(generics.CreateAPIView):
    serializer_class = FeedbackSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class AdminFeedbackListView(generics.ListAPIView):
    serializer_class = FeedbackSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != 'admin':
            return Feedback.objects.none()
        return Feedback.objects.all().order_by('-created_at')

class FeedbackResolveView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, feedback_id):
        if request.user.role != 'admin':
            return Response({"detail": "Not authorized."}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            feedback = Feedback.objects.get(id=feedback_id)
            feedback.is_resolved = True
            feedback.save()
            return Response({"message": "Feedback resolved successfully."})
        except Feedback.DoesNotExist:
            return Response({"detail": "Feedback not found."}, status=status.HTTP_404_NOT_FOUND)