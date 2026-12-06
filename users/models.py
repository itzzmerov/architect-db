from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from datetime import timedelta

class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('client', 'Client'),
        ('designer', 'Designer'),
        ('admin', 'Admin'),
    )
    
    STATUS_CHOICES = (
        ('pending', 'Pending Verification'),
        ('verified', 'Verified'),
        ('rejected', 'Rejected'),
        ('suspended', 'Suspended'),
    )
    
    SEX_CHOICES = (
        ('male', 'Male'),
        ('female', 'Female'),
    )
    
    # Basic Info
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='client')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='verified')
    
    # Personal Information
    first_name = models.CharField(max_length=50)
    middle_name = models.CharField(max_length=50, blank=True, null=True)
    last_name = models.CharField(max_length=50)
    suffix = models.CharField(max_length=10, blank=True, null=True)
    date_of_birth = models.DateField(blank=True, null=True)
    sex = models.CharField(max_length=10, choices=SEX_CHOICES, blank=True, null=True)
    
    # Contact Information
    email = models.EmailField(unique=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    
    # Address
    region = models.CharField(max_length=100, blank=True, null=True)
    province = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    barangay = models.CharField(max_length=100, blank=True, null=True)
    street_address = models.TextField(blank=True, null=True)
    zip_code = models.CharField(max_length=10, blank=True, null=True)
    
    # Designer Specific Fields
    profession = models.CharField(max_length=100, blank=True, null=True)
    company_name = models.CharField(max_length=100, blank=True, null=True)
    years_of_experience = models.IntegerField(blank=True, null=True)
    professional_bio = models.TextField(blank=True, null=True)
    license_type = models.CharField(max_length=100, blank=True, null=True)
    prc_license_number = models.CharField(max_length=50, blank=True, null=True)
    license_expiration_date = models.DateField(blank=True, null=True)
    
    # Verification Fields
    gov_id_type = models.CharField(max_length=100, blank=True, null=True)
    gov_id_number = models.CharField(max_length=50, blank=True, null=True)
    gov_id_front = models.URLField(blank=True, null=True)
    gov_id_back = models.URLField(blank=True, null=True)
    selfie_with_id = models.URLField(blank=True, null=True)
    prc_license_front = models.URLField(blank=True, null=True)
    prc_license_back = models.URLField(blank=True, null=True)
    certificate_of_registration = models.URLField(blank=True, null=True)
    
    # Account
    username = models.CharField(max_length=150, unique=True)
    profile_picture = models.URLField(blank=True, null=True)
    
    # Agreements
    agreed_to_terms = models.BooleanField(default=False)
    agreed_to_privacy = models.BooleanField(default=False)
    agreed_to_verification = models.BooleanField(default=False)
    info_certified_true = models.BooleanField(default=False)
    license_certified_valid = models.BooleanField(default=False)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    verified_at = models.DateTimeField(blank=True, null=True)
    rejected_at = models.DateTimeField(blank=True, null=True)
    rejection_reason = models.TextField(blank=True, null=True)

    #OTP
    otp_code = models.CharField(max_length=6, blank=True, null=True)
    otp_expires_at = models.DateTimeField(blank=True, null=True)

    # Change tracking
    username_changes_count = models.IntegerField(default=0)
    email_changes_count = models.IntegerField(default=0)
    MAX_USERNAME_CHANGES = 5
    MAX_EMAIL_CHANGES = 5

    def is_otp_valid(self):
        """Helper method to check if OTP is valid and not expired"""
        if self.otp_code and self.otp_expires_at:
            return self.otp_expires_at > timezone.now()
        return False

    def __str__(self):
        return f"{self.username} ({self.get_role_display()}) - {self.get_status_display()}"
        
    @property
    def is_client(self):
        return self.role == 'client'

    @property
    def is_designer(self):
        return self.role == 'designer'
    
    @property
    def is_pending(self):
        return self.status == 'pending'
    
    @property
    def is_verified(self):
        return self.status == 'verified'

class Feedback(models.Model):
    TYPE_CHOICES = (
        ('bug', 'Bug Report'),
        ('feedback', 'Feedback'),
    )
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='feedbacks')
    feedback_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    message = models.TextField()
    images = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_resolved = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.get_feedback_type_display()} by {self.user.username}"