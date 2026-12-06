from rest_framework import serializers
from .models import CustomUser, Feedback
from django.contrib.auth.password_validation import validate_password
from django.core.validators import EmailValidator
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
import random

class UserRegistrationSerializer(serializers.ModelSerializer):
    # 1. EXPLICITLY DECLARE FIELDS TO REMOVE AUTOMATIC UNIQUE VALIDATORS
    username = serializers.CharField(validators=[])
    email = serializers.EmailField(validators=[])
    
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = CustomUser
        fields = [
            # Personal Info
            'first_name', 'middle_name', 'last_name', 'suffix',
            'date_of_birth', 'sex', 'role',
            # Contact Info
            'email', 'phone_number',
            # Address
            'region', 'province', 'city', 'barangay', 'street_address', 'zip_code',
            # Designer Specific
            'profession', 'company_name', 'years_of_experience', 'professional_bio',
            'license_type', 'prc_license_number', 'license_expiration_date',
            # Verification (URLs from Cloudinary)
            'gov_id_type', 'gov_id_number',
            'gov_id_front', 'gov_id_back', 'selfie_with_id',
            'prc_license_front', 'prc_license_back', 'certificate_of_registration',
            # Account
            'username', 'password', 'password2',
            # Agreements
            'agreed_to_terms', 'agreed_to_privacy', 'agreed_to_verification',
            'info_certified_true', 'license_certified_valid',
        ]
        read_only_fields = ['status', 'profile_picture', 'verified_at', 'rejected_at', 'rejection_reason']
        
        extra_kwargs = {
            'password': {'write_only': True},
            'password2': {'write_only': True},
        }

    # 2. CUSTOM VALIDATION FOR USERNAME
    def validate_username(self, value):
        if CustomUser.objects.filter(username=value).exists():
            user = CustomUser.objects.get(username=value)
            # If the existing user is NOT rejected, block it
            if user.status != 'rejected':
                raise serializers.ValidationError("A user with this username already exists.")
        return value

    # 3. CUSTOM VALIDATION FOR EMAIL
    def validate_email(self, value):
        if CustomUser.objects.filter(email=value).exists():
            user = CustomUser.objects.get(email=value)
            # If the existing user is NOT rejected, block it
            if user.status != 'rejected':
                raise serializers.ValidationError("A user with this email already exists.")
        return value

    def to_internal_value(self, data):
        data = dict(data) if not isinstance(data, dict) else data.copy()

        if 'years_of_experience' in data:
            val = str(data['years_of_experience']).strip()
            if not val:
                data.pop('years_of_experience', None)
            else:
                try:
                    data['years_of_experience'] = int(val)
                except (ValueError, TypeError):
                    data.pop('years_of_experience', None)

        date_fields = ['license_expiration_date', 'date_of_birth']
        for field in date_fields:
            if field in data:
                val = str(data[field]).strip()
                if not val:
                    data.pop(field, None)
                elif len(val) == 10 and val[2] == '-' and val[5] == '-':
                    month, day, year = val.split('-')
                    data[field] = f"{year}-{month}-{day}"

        try:
            return super().to_internal_value(data)
        except serializers.ValidationError as e:
            raise e

    def validate(self, attrs):
        if attrs.get('password') != attrs.get('password2'):
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        
        role = attrs.get('role', 'client')
        
        if role == 'client':
            if not attrs.get('gov_id_type'):
                raise serializers.ValidationError({"gov_id_type": "Government ID type is required for clients."})
            if not attrs.get('gov_id_number'):
                raise serializers.ValidationError({"gov_id_number": "Government ID number is required for clients."})
            if not attrs.get('gov_id_front'):
                raise serializers.ValidationError({"gov_id_front": "Government ID front image is required for clients."})
            if not attrs.get('info_certified_true'):
                raise serializers.ValidationError({"info_certified_true": "You must certify that all information is true."})
        
        elif role == 'designer':
            if not attrs.get('profession'):
                raise serializers.ValidationError({"profession": "Profession is required for designers."})
            if not attrs.get('years_of_experience'):
                raise serializers.ValidationError({"years_of_experience": "Years of experience is required for designers."})
            if not attrs.get('license_type'):
                raise serializers.ValidationError({"license_type": "License type is required for designers."})
            if not attrs.get('prc_license_number'):
                raise serializers.ValidationError({"prc_license_number": "PRC license number is required for designers."})
            if not attrs.get('license_expiration_date'):
                raise serializers.ValidationError({"license_expiration_date": "License expiration date is required for designers."})
            if not attrs.get('prc_license_front'):
                raise serializers.ValidationError({"prc_license_front": "PRC license front image is required for designers."})
            if not attrs.get('gov_id_type'):
                raise serializers.ValidationError({"gov_id_type": "Government ID type is required for designers."})
            if not attrs.get('gov_id_number'):
                raise serializers.ValidationError({"gov_id_number": "Government ID number is required for designers."})
            if not attrs.get('gov_id_front'):
                raise serializers.ValidationError({"gov_id_front": "Government ID front image is required for designers."})
            if not attrs.get('license_certified_valid'):
                raise serializers.ValidationError({"license_certified_valid": "You must certify your license is valid."})
            if not attrs.get('agreed_to_verification'):
                raise serializers.ValidationError({"agreed_to_verification": "You must agree to the verification process."})
        
        if not attrs.get('agreed_to_terms'):
            raise serializers.ValidationError({"agreed_to_terms": "You must agree to the Terms and Conditions."})
        if not attrs.get('agreed_to_privacy'):
            raise serializers.ValidationError({"agreed_to_privacy": "You must agree to the Privacy Policy."})
        
        return attrs

    # 4. CREATE OR UPDATE LOGIC
    def create(self, validated_data):
        validated_data.pop('password2')
        password = validated_data.pop('password')
        username = validated_data.get('username')
        
        # Check if this is a re-registration of a rejected account
        existing_user = CustomUser.objects.filter(
            username=username, 
            status='rejected'
        ).first()
        
        if existing_user:
            # UPDATE the existing rejected user
            existing_user.status = 'pending'
            existing_user.rejection_reason = None
            existing_user.rejected_at = None
            existing_user.verified_at = None
            
            # Update all fields with new data
            for field, value in validated_data.items():
                setattr(existing_user, field, value)
            
            existing_user.set_password(password)
            existing_user.save()
            
            return existing_user
        else:
            # CREATE a new user (normal registration)
            validated_data['status'] = 'pending'
            user = CustomUser.objects.create(**validated_data)
            user.set_password(password)
            user.save()
            return user

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = [
            'id', 'username', 'email', 'first_name', 'middle_name', 'last_name', 'suffix',
            'role', 'status', 'profile_picture', 'phone_number', 'date_of_birth', 'sex',
            'region', 'province', 'city', 'barangay', 'street_address', 'zip_code',
            'profession', 'company_name', 'years_of_experience', 'professional_bio',
            'license_type', 'prc_license_number', 'license_expiration_date',
            'gov_id_type', 'gov_id_number',
        ]
        read_only_fields = fields

class UserProfileUpdateSerializer(serializers.ModelSerializer):
    full_address = serializers.SerializerMethodField()
    remaining_username_changes = serializers.SerializerMethodField()
    remaining_email_changes = serializers.SerializerMethodField()
    
    class Meta:
        model = CustomUser
        fields = [
            # Personal Information
            'first_name', 'middle_name', 'last_name', 'suffix',
            'date_of_birth', 'sex',
            
            # Contact Information
            'username', 'email', 'phone_number',
            
            # Address
            'region', 'province', 'city', 'barangay', 'street_address', 'zip_code',
            
            # Designer-Specific
            'profession', 'company_name', 'years_of_experience', 'professional_bio',
            
            # Verification (read-only)
            'gov_id_type', 'gov_id_number', 'gov_id_front', 'gov_id_back', 'selfie_with_id',
            'prc_license_front', 'prc_license_back', 'certificate_of_registration',
            
            # Profile Picture
            'profile_picture',
            
            # Computed fields
            'full_address', 'remaining_username_changes', 'remaining_email_changes'
        ]
        read_only_fields = [
            'full_address', 'remaining_username_changes', 'remaining_email_changes',
            'gov_id_type', 'gov_id_number', 'gov_id_front', 'gov_id_back', 'selfie_with_id',
            'prc_license_front', 'prc_license_back', 'certificate_of_registration'
        ]
    
    def get_full_address(self, obj):
        parts = [
            obj.street_address,
            obj.barangay,
            obj.city,
            obj.province,
            obj.region,
            obj.zip_code
        ]
        address_parts = [str(p).strip() for p in parts if p]
        return ', '.join(address_parts) if address_parts else None
    
    def get_remaining_username_changes(self, obj):
        return obj.MAX_USERNAME_CHANGES - obj.username_changes_count
    
    def get_remaining_email_changes(self, obj):
        return obj.MAX_EMAIL_CHANGES - obj.email_changes_count
    
    def validate_username(self, value):
        instance = self.instance
        
        # If username is not changing, allow it
        if instance and instance.username == value:
            return value
        
        # Check if user has remaining changes
        if instance and instance.username_changes_count >= instance.MAX_USERNAME_CHANGES:
            raise serializers.ValidationError(
                f"You have reached the maximum limit of {instance.MAX_USERNAME_CHANGES} username changes."
            )
        
        # Check uniqueness
        if CustomUser.objects.filter(username=value).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        
        return value
    
    def validate_email(self, value):
        instance = self.instance
        
        # If email is not changing, allow it
        if instance and instance.email == value:
            return value
        
        # Check if user has remaining changes
        if instance and instance.email_changes_count >= instance.MAX_EMAIL_CHANGES:
            raise serializers.ValidationError(
                f"You have reached the maximum limit of {instance.MAX_EMAIL_CHANGES} email changes."
            )
        
        # Check uniqueness
        if CustomUser.objects.filter(email=value).exclude(pk=instance.pk).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        
        return value
    
    def update(self, instance, validated_data):
        # Track username changes
        if 'username' in validated_data and validated_data['username'] != instance.username:
            instance.username_changes_count += 1
        
        # Track email changes
        if 'email' in validated_data and validated_data['email'] != instance.email:
            instance.email_changes_count += 1
        
        # Update all other fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        instance.save()
        return instance

class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        try:
            user = CustomUser.objects.get(email=value)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError("User with this email does not exist.")
        return value

    def save(self):
        email = self.validated_data['email']
        user = CustomUser.objects.get(email=email)
        
        otp = str(random.randint(100000, 999999))
        user.otp_code = otp
        user.otp_expires_at = timezone.now() + timedelta(minutes=10)
        user.save()

        subject = "ARchitect Password Reset OTP"
        message = f"Your OTP code for password reset is: {otp}\n\nThis code will expire in 10 minutes."
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
        
        return user

class VerifyOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)

    def validate(self, attrs):
        email = attrs.get('email')
        otp = attrs.get('otp')
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError("Invalid email.")

        if not user.is_otp_valid() or user.otp_code != otp:
            raise serializers.ValidationError("Invalid or expired OTP.")
            
        return attrs

class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6)
    new_password = serializers.CharField(min_length=8)

    def validate(self, attrs):
        email = attrs.get('email')
        otp = attrs.get('otp')
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            raise serializers.ValidationError("Invalid email.")

        if not user.is_otp_valid() or user.otp_code != otp:
            raise serializers.ValidationError("Invalid or expired OTP.")
            
        return attrs

    def save(self):
        email = self.validated_data['email']
        new_password = self.validated_data['new_password']
        user = CustomUser.objects.get(email=email)
        
        user.set_password(new_password)
        user.otp_code = None
        user.otp_expires_at = None
        user.save()
        
        return user

class FeedbackSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = Feedback
        fields = ['id', 'user', 'user_name', 'feedback_type', 'message', 'images', 'created_at', 'is_resolved']
        read_only_fields = ['user', 'created_at', 'is_resolved']