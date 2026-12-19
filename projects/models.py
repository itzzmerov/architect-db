from django.db import models
from users.models import CustomUser
from django.utils import timezone

class DesignRequest(models.Model):
    STATUS_CHOICES = [
        ('waiting', 'Waiting for Proposals'),
        ('pending_requests', 'Proposals Received'),
        ('waiting_approval', 'Proposal Sent (Waiting Approval)'),
        ('in_progress', 'In Progress'),
        ('design_uploaded', 'Design Uploaded'),
        ('design_approval_waiting', 'Design Approval Waiting'),
        ('revision_requested', 'Revision Requested'),
        ('design_reuploaded', 'Design Reuploaded'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('cancellation_approval_waiting', 'Cancellation Approval Waiting'),
        ('purchased', 'Purchased (Pre-made Design)'),
    ]

    HOUSE_TYPE_CHOICES = [
        ('bungalow', 'Bungalow'),
        ('duplex', 'Duplex'),
        ('studio', 'Studio'),
        ('cabin', 'Cabin'),
    ]

    HOUSE_STYLE_CHOICES = [
        ('modern', 'Modern'),
        ('ranch', 'Ranch'),
        ('mid_century_modern', 'Mid-Century Modern'),
        ('cape_cod', 'Cape Cod'),
        ('tudor', 'Tudor'),
        ('mediterranean', 'Mediterranean'),
        ('contemporary', 'Contemporary'),
        ('colonial', 'Colonial'),
        ('log_home', 'Log Home'),
    ]

    DESIGN_STYLE_CHOICES = [
        ('modern', 'Modern'),
        ('minimalist', 'Minimalist'),
        ('tropical', 'Tropical'),
        ('industrial', 'Industrial'),
        ('scandinavian', 'Scandinavian'),
        ('traditional', 'Traditional Filipino'),
        ('other', 'Other'),
    ]

    TERRAIN_CHOICES = [
        ('flat', 'Flat'),
        ('sloping', 'Sloping'),
        ('irregular_shape', 'Irregular Shape'),
    ]

    pre_made_design = models.ForeignKey('PreMadeDesign', on_delete=models.SET_NULL, null=True, blank=True, related_name='resulting_projects')

    # --- Core Info ---
    client = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='client_requests')
    designer = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='designer_requests')
    project_title = models.CharField(max_length=255)
    status = models.CharField(max_length=100, choices=STATUS_CHOICES, default='pending')
    date_submitted = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    # 🔧 NEW: Field to hide the request from designers
    is_hidden = models.BooleanField(default=False, help_text="If true, the request is hidden from designers.")

    # --- House Details ---
    house_type = models.CharField(max_length=50, choices=HOUSE_TYPE_CHOICES)
    house_style = models.CharField(max_length=50, choices=HOUSE_STYLE_CHOICES, blank=True, null=True)
    floor_area = models.DecimalField(max_digits=10, decimal_places=2, help_text="in square meters")
    
    # 🔧 UPDATED: Multiple cover/reference images
    cover_images = models.JSONField(default=list, blank=True, null=True, help_text="List of Cloudinary URLs for cover and reference images")
    design_file = models.URLField(blank=True, null=True, help_text="URL to the 3D design file or placeholder image")
    
    # 🔧 NEW: Spatial requirements and counts (replaces num_storeys & num_rooms)
    spatial_requirements = models.JSONField(default=list, blank=True, null=True, help_text="List of spatial requirements (e.g., ['Multi-Storey: 2', 'Sleeping Areas: 3'])")
    spatial_counts = models.JSONField(default=dict, blank=True, null=True, help_text="Dictionary of counts for each spatial requirement")
    design_preferences = models.JSONField(default=list, blank=True, null=True, help_text="List of design preferences")
    
    # --- Lot Information ---
    lot_area = models.DecimalField(max_digits=10, decimal_places=2, help_text="in square meters")
    lot_images = models.JSONField(default=list, blank=True, null=True, help_text="List of Cloudinary URLs for lot images")
    location_address = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    
    # --- Improved Fields ---
    lot_classification = models.CharField(max_length=50, blank=True, null=True, help_text="e.g., Corner Lot, Interior Lot")
    terrain_type = models.CharField(max_length=20, choices=TERRAIN_CHOICES, blank=True, null=True)
    zoning_type = models.CharField(max_length=50, blank=True, null=True, help_text="e.g., Residential, Commercial")
    has_hoa_rules = models.BooleanField(default=False)
    hoa_rules_details = models.TextField(blank=True, null=True)

    # --- Design Preferences ---
    design_style = models.CharField(max_length=50, choices=DESIGN_STYLE_CHOICES, blank=True, null=True)
    preferred_preferences = models.TextField(help_text="Comma separated list", blank=True, null=True) 
    additional_notes = models.TextField(blank=True, null=True)

    # --- Budget & Timeline ---
    budget_min = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    budget_max = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    target_completion_date = models.DateField(blank=True, null=True)

    designer_proposal = models.TextField(blank=True, null=True, help_text="Message from designer when accepting")
    cancellation_reason = models.TextField(blank=True, null=True, help_text="Reason provided by designer if cancelled")
    cancellation_requested_at = models.DateTimeField(null=True, blank=True, help_text="Timestamp when cancellation was requested")

    def __str__(self):
        return f"{self.project_title} ({self.client.username})"

class DesignerProposal(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Client Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    request = models.ForeignKey(DesignRequest, on_delete=models.CASCADE, related_name='proposals')
    designer = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='design_proposals')
    proposal_message = models.TextField(blank=True, null=True, help_text="Designer's proposal message")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Proposal by {self.designer.username} for {self.request.project_title}"
class Notification(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification for {self.user.username}: {self.message[:50]}"

class Message(models.Model):
    sender = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    
    design_request = models.ForeignKey(DesignRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='messages')

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f"{self.sender.username} -> {self.receiver.username}: {self.content[:30]}"

class AppSettings(models.Model):
    app_name = models.CharField(max_length=255, default="ARchitect")
    app_version = models.CharField(max_length=50, default="1.0.0")
    terms_and_conditions = models.TextField(default="Terms and Conditions go here...")
    privacy_policy = models.TextField(default="Privacy Policy goes here...")
    is_maintenance_mode = models.BooleanField(default=False)
    date_established = models.DateField(auto_now_add=True)

    class Meta:
        verbose_name = "App Setting"
        verbose_name_plural = "App Settings"

    @classmethod
    def load(cls):
        # 🔧 This guarantees a record always exists, even on a fresh database
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        # 🔧 Force the primary key to always be 1 (Singleton pattern)
        self.pk = 1
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        # 🔧 Prevent accidental deletion of the main settings record
        pass

class PreMadeDesign(models.Model):
    HOUSE_TYPE_CHOICES = (
        ('bungalow', 'Bungalow'),
        ('duplex', 'Duplex'),
        ('studio', 'Studio'),
        ('cabin', 'Cabin'),
    )
    
    HOUSE_STYLE_CHOICES = (
        ('modern', 'Modern'),
        ('ranch', 'Ranch'),
        ('mid_century_modern', 'Mid-Century Modern'),
        ('cape_cod', 'Cape Cod'),
        ('tudor', 'Tudor'),
        ('mediterranean', 'Mediterranean'),
        ('contemporary', 'Contemporary'),
        ('colonial', 'Colonial'),
        ('log_home', 'Log Home'),
    )
    
    DESIGN_STYLE_CHOICES = (
        ('modern', 'Modern'),
        ('minimalist', 'Minimalist'),
        ('tropical', 'Tropical'),
        ('industrial', 'Industrial'),
        ('scandinavian', 'Scandinavian'),
        ('traditional_filipino', 'Traditional Filipino'),
        ('other', 'Other'),
    )
    
    LOT_CLASSIFICATION_CHOICES = (
        ('interior_lot', 'Interior Lot'),
        ('corner_lot', 'Corner Lot'),
        ('cul_de_sac', 'Cul-de-sac'),
    )
    
    TERRAIN_TYPE_CHOICES = (
        ('flat', 'Flat'),
        ('sloping', 'Sloping'),
        ('irregular_shape', 'Irregular Shape'),
    )
    
    ZONING_TYPE_CHOICES = (
        ('residential', 'Residential'),
        ('commercial', 'Commercial'),
        ('agricultural', 'Agricultural'),
        ('industrial', 'Industrial'),
        ('mixed_use', 'Mixed-Use'),
    )
    
    designer = models.ForeignKey(
        CustomUser, 
        on_delete=models.CASCADE, 
        related_name='pre_made_designs', 
        limit_choices_to={'role': 'designer'}
    )
    
    # Basic Information
    project_title = models.CharField(max_length=200)
    cover_images = models.JSONField(
        default=list, 
        blank=True, 
        null=True, 
        help_text="List of Cloudinary URLs for cover images"
    )
    design_file = models.URLField(blank=True, null=True, help_text="URL to the 3D design file or placeholder image")
    
    # Design Specifications
    house_type = models.CharField(max_length=50, choices=HOUSE_TYPE_CHOICES)
    house_style = models.CharField(max_length=50, choices=HOUSE_STYLE_CHOICES, blank=True, null=True)
    design_style = models.CharField(max_length=50, choices=DESIGN_STYLE_CHOICES, blank=True, null=True)
    floor_area = models.FloatField(help_text="Floor area in square meters")
    
    # 🔧 NEW: Spatial requirements and counts (replaces num_storeys & num_rooms)
    spatial_requirements = models.JSONField(default=list, blank=True, null=True, help_text="List of spatial requirements")
    spatial_counts = models.JSONField(default=dict, blank=True, null=True, help_text="Dictionary of counts for each spatial requirement")
    design_preferences = models.JSONField(default=list, blank=True, null=True, help_text="List of design preferences")
    
    # Budget
    budget_min = models.FloatField(null=True, blank=True)
    budget_max = models.FloatField(null=True, blank=True)

    # Design Price
    price_min = models.FloatField(null=True, blank=True, help_text="Minimum price for the design")
    price_max = models.FloatField(null=True, blank=True, help_text="Maximum price for the design")
    
    # Lot Information
    lot_area_min = models.FloatField(help_text="Minimum lot area required (sqm)")
    lot_area_max = models.FloatField(help_text="Maximum lot area suitable (sqm)")
    lot_classification = models.CharField(
        max_length=50, 
        choices=LOT_CLASSIFICATION_CHOICES,
        blank=True,
        null=True
    )
    terrain_types = models.JSONField(
        default=list, 
        blank=True, 
        help_text="List of suitable terrain types"
    )
    zoning_type = models.CharField(
        max_length=50, 
        choices=ZONING_TYPE_CHOICES,
        blank=True,
        null=True
    )

    is_active = models.BooleanField(default=True)
    is_sold = models.BooleanField(default=False, help_text="True if a client has been approved to buy this design")
    sold_to = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='purchased_designs')
    sold_date = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.project_title} by {self.designer.first_name} {self.designer.last_name}"


class DesignPurchase(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    design = models.ForeignKey(PreMadeDesign, on_delete=models.CASCADE, related_name='purchase_requests')
    client = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='design_purchases')
    price_offered = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text="Price offered by the client")
    message = models.TextField(blank=True, null=True, help_text="Client's initial message or specific requirements")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        
    def __str__(self):
        return f"Purchase request for {self.design.project_title} by {self.client.username}"