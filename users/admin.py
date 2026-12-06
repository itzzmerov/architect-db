from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html, mark_safe
from django.utils import timezone
from .models import CustomUser, Feedback # 🔧 Added Feedback to imports

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    # 1. COLUMNS: Show these fields in the main user list table
    list_display = (
        'username', 
        'email', 
        'full_name',
        'role', 
        'status', 
        'registration_date',
        'view_verification_docs',
    )
    
    # 2. FILTERS: Add a right sidebar to filter users by Status, Role, etc.
    list_filter = (
        'status', 
        'role', 
        'is_staff', 
        'is_active', 
        'date_joined',
        'agreed_to_terms',
        'agreed_to_privacy',
    )
    
    # 3. SEARCH: Allow searching by these fields at the top of the page
    search_fields = (
        'username', 
        'email', 
        'first_name', 
        'last_name',
        'middle_name',
        'phone_number',
        'profession',
        'company_name',
    )
    
    # 4. QUICK EDIT: Allow changing the 'status' directly from the list view!
    list_editable = ('status',)
    
    # 5. ORDERING: Show most recent registrations first
    ordering = ('-date_joined',)
    
    # 6. READONLY FIELDS: Fields that should not be edited
    readonly_fields = (
        'created_at',
        'updated_at',
        'verified_at',
        'rejected_at',
        'last_login',
        'date_joined',
        'view_gov_id_front',
        'view_gov_id_back',
        'view_selfie_with_id',
        'view_prc_license_front',
        'view_prc_license_back',
        'view_certificate_of_registration',
        'view_profile_picture',
    )

    # 7. DETAIL VIEW: Completely override fieldsets to avoid duplicates
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        
        ('Personal Information', {'fields': (
            'role', 'first_name', 'last_name', 'middle_name', 'suffix', 
            'date_of_birth', 'sex', 'phone_number', 'email',
            'view_profile_picture',
        )}),
        
        ('Address', {'fields': (
            'region', 'province', 'city', 'barangay', 'street_address', 'zip_code'
        )}),
        
        ('Professional Info (For Designers)', {
            'fields': (
                'profession', 'company_name', 'years_of_experience', 'professional_bio', 
                'license_type', 'prc_license_number', 'license_expiration_date'
            ),
            'classes': ('collapse',)
        }),
        
        ('Government ID Verification', {
            'fields': (
                'gov_id_type', 
                'gov_id_number',
                ('gov_id_front', 'view_gov_id_front'),
                ('gov_id_back', 'view_gov_id_back'),
                ('selfie_with_id', 'view_selfie_with_id'),
            ),
            'classes': ('collapse',)
        }),
        
        ('PRC License Verification (For Designers)', {
            'fields': (
                ('prc_license_front', 'view_prc_license_front'),
                ('prc_license_back', 'view_prc_license_back'),
                ('certificate_of_registration', 'view_certificate_of_registration'),
            ),
            'classes': ('collapse',)
        }),
        
        ('Admin Verification Tracking', {
            'fields': (
                'status', 
                'verified_at', 
                'rejected_at', 
                'rejection_reason'
            ),
            'description': 'Update the status to verify or reject this user. Add a rejection reason if rejecting.'
        }),
        
        ('Agreements & Certifications', {
            'fields': (
                'agreed_to_terms', 
                'agreed_to_privacy', 
                'agreed_to_verification', 
                'info_certified_true', 
                'license_certified_valid'
            ),
            'classes': ('collapse',)
        }),
        
        ('Permissions', {
            'fields': (
                'is_active', 
                'is_staff', 
                'is_superuser', 
                'groups', 
                'user_permissions'
            ),
            'classes': ('collapse',)
        }),
        
        ('Timestamps', {
            'fields': (
                'created_at',
                'updated_at',
                'last_login',
                'date_joined'
            ),
            'classes': ('collapse',)
        }),
    )

    # Required when overriding fieldsets so the "Add User" page still works
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': (
                'username', 
                'password1', 
                'password2', 
                'email', 
                'first_name',
                'last_name',
                'role',
                'status'
            ),
        }),
    )

    # Custom Methods for Display
    
    def full_name(self, obj):
        """Display full name in list view"""
        name = f"{obj.first_name} {obj.last_name}"
        if obj.middle_name:
            name = f"{obj.first_name} {obj.middle_name} {obj.last_name}"
        if obj.suffix:
            name += f" {obj.suffix}"
        return name
    full_name.short_description = 'Full Name'
    full_name.admin_order_field = 'last_name'
    
    def registration_date(self, obj):
        """Display registration date in a friendly format"""
        return obj.date_joined.strftime('%b %d, %Y %I:%M %p')
    registration_date.short_description = 'Registered'
    registration_date.admin_order_field = 'date_joined'
    
    def view_verification_docs(self, obj):
        """Show a button to view verification documents"""
        if obj.role == 'designer':
            return format_html(
                '<a class="button" href="{}" target="_blank">View Docs</a>',
                f'/admin/users/customuser/{obj.id}/change/'
            )
        elif obj.gov_id_front:
            return format_html(
                '<a class="button" href="{}" target="_blank">View ID</a>',
                f'/admin/users/customuser/{obj.id}/change/'
            )
        return mark_safe('<span style="color: #999;">No docs</span>')
    view_verification_docs.short_description = 'Documents'
    
    # Image Display Methods
    
    def _display_cloudinary_image(self, url, label):
        """Helper method to display Cloudinary images"""
        if url:
            return format_html(
                '<div style="margin: 10px 0;">'
                '<a href="{}" target="_blank">'
                '<img src="{}" style="max-width: 300px; max-height: 300px; '
                'border: 2px solid #ddd; border-radius: 8px; '
                'box-shadow: 0 2px 8px rgba(0,0,0,0.1);" />'
                '</a>'
                '<br><a href="{}" target="_blank" '
                'style="color: #22B8B2; text-decoration: none; font-weight: bold;">'
                '🔗 Open in new tab</a>'
                '</div>',
                url, url, url
            )
        return mark_safe(f'<span style="color: #999;">No {label} uploaded</span>')
    
    def view_profile_picture(self, obj):
        """Display profile picture"""
        return self._display_cloudinary_image(obj.profile_picture, 'profile picture')
    view_profile_picture.short_description = 'Profile Picture Preview'
    
    def view_gov_id_front(self, obj):
        """Display government ID front"""
        return self._display_cloudinary_image(obj.gov_id_front, 'ID front')
    view_gov_id_front.short_description = 'Government ID (Front) Preview'
    
    def view_gov_id_back(self, obj):
        """Display government ID back"""
        return self._display_cloudinary_image(obj.gov_id_back, 'ID back')
    view_gov_id_back.short_description = 'Government ID (Back) Preview'
    
    def view_selfie_with_id(self, obj):
        """Display selfie with ID"""
        return self._display_cloudinary_image(obj.selfie_with_id, 'selfie')
    view_selfie_with_id.short_description = 'Selfie with ID Preview'
    
    def view_prc_license_front(self, obj):
        """Display PRC license front"""
        return self._display_cloudinary_image(obj.prc_license_front, 'PRC license front')
    view_prc_license_front.short_description = 'PRC License (Front) Preview'
    
    def view_prc_license_back(self, obj):
        """Display PRC license back"""
        return self._display_cloudinary_image(obj.prc_license_back, 'PRC license back')
    view_prc_license_back.short_description = 'PRC License (Back) Preview'
    
    def view_certificate_of_registration(self, obj):
        """Display certificate of registration"""
        return self._display_cloudinary_image(obj.certificate_of_registration, 'certificate')
    view_certificate_of_registration.short_description = 'Certificate of Registration Preview'
    
    # Custom Admin Actions
    
    @admin.action(description='✓ Verify selected users')
    def verify_users(self, request, queryset):
        """Bulk verify users"""
        count = queryset.filter(status='pending').update(
            status='verified',
            verified_at=timezone.now()
        )
        self.message_user(
            request, 
            f'{count} user(s) have been verified successfully.',
            level='success'
        )
    verify_users.short_description = '✓ Verify selected users'
    
    @admin.action(description='✗ Reject selected users')
    def reject_users(self, request, queryset):
        """Bulk reject users (requires confirmation)"""
        count = queryset.filter(status='pending').update(
            status='rejected',
            rejected_at=timezone.now(),
            rejection_reason='Rejected by admin during bulk action'
        )
        self.message_user(
            request, 
            f'{count} user(s) have been rejected.',
            level='warning'
        )
    reject_users.short_description = '✗ Reject selected users'
    
    # Register custom actions
    actions = [verify_users, reject_users]
    
    # Custom save method to auto-set timestamps
    def save_model(self, request, obj, form, change):
        """Auto-set verification timestamps when status changes"""
        if change:  # Only on update, not creation
            try:
                old_obj = CustomUser.objects.get(pk=obj.pk)
                
                # If status changed to verified
                if old_obj.status != 'verified' and obj.status == 'verified':
                    obj.verified_at = timezone.now()
                    obj.rejected_at = None
                    obj.rejection_reason = None
                
                # If status changed to rejected
                elif old_obj.status != 'rejected' and obj.status == 'rejected':
                    obj.rejected_at = timezone.now()
                    obj.verified_at = None
                    
            except CustomUser.DoesNotExist:
                pass
        
        super().save_model(request, obj, form, change)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    # Show these columns in the list view
    list_display = (
        'user', 
        'feedback_type', 
        'message_preview', 
        'created_at', 
        'is_resolved'
    )
    
    # Sidebar filters
    list_filter = (
        'feedback_type', 
        'is_resolved', 
        'created_at'
    )
    
    # Search bar
    search_fields = (
        'user__username', 
        'user__email', 
        'message'
    )
    
    # Allow toggling the 'is_resolved' checkbox directly from the list view
    list_editable = ('is_resolved',)
    
    # Order by newest first
    ordering = ('-created_at',)
    
    # Read-only fields
    readonly_fields = ('user', 'created_at')

    # Custom method to truncate long messages in the list view
    def message_preview(self, obj):
        if len(obj.message) > 60:
            return obj.message[:60] + "..."
        return obj.message
    message_preview.short_description = 'Message Preview'