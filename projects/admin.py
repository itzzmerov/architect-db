from django.contrib import admin
from .models import DesignRequest, Notification, Message, PreMadeDesign, DesignPurchase, DesignerProposal

@admin.register(DesignRequest)
class DesignRequestAdmin(admin.ModelAdmin):
    list_display = ('project_title', 'client', 'designer', 'status', 'house_type', 'date_submitted')
    list_filter = ('status', 'house_type', 'house_style', 'design_style', 'date_submitted')
    search_fields = ('project_title', 'client__username', 'designer__username', 'location_address')
    list_editable = ('status',)
    
    fieldsets = (
        ('Core Information', {
            'fields': ('client', 'designer', 'project_title', 'status', 'date_submitted')
        }),
        ('House Details', {
            'fields': ('house_type', 'house_style', 'num_storeys', 'num_rooms', 'floor_area', 'cover_image')
        }),
        ('Design Files & References', {
            'fields': ('design_file', 'reference_images'),
            'description': 'Paste the Cloudinary URL of the .glb 3D model here. Reference images are stored as JSON arrays.'
        }),
        ('Lot Information', {
            'fields': (
                'lot_area', 'lot_images', 'location_address', 'latitude', 'longitude',
                'lot_classification', 'terrain_type', 'zoning_type'
            )
        }),
        ('HOA Rules', {
            'fields': ('has_hoa_rules', 'hoa_rules_details'),
            'classes': ('collapse',)
        }),
        ('Design Preferences', {
            'fields': ('design_style', 'spatial_requirements', 'design_preferences', 'preferred_preferences', 'additional_notes'),
            'description': 'Spatial requirements and design preferences are stored as JSON arrays.'
        }),
        ('Budget & Timeline', {
            'fields': ('budget_min', 'budget_max', 'target_completion_date')
        }),
    )
    
    readonly_fields = ('date_submitted',)

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'message', 'is_read', 'created_at')
    list_filter = ('is_read', 'created_at')
    search_fields = ('user__username', 'message')
    list_editable = ('is_read',)

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'receiver', 'content', 'timestamp')
    list_filter = ('timestamp',)
    search_fields = ('sender__username', 'receiver__username', 'content')

@admin.register(PreMadeDesign)
class PreMadeDesignAdmin(admin.ModelAdmin):
    list_display = [
        'project_title',
        'designer',
        'house_type',
        'house_style',
        'floor_area',
        'price_range',
        'budget_range',
        'is_active',
        'is_sold',      
        'created_at'
    ]
    list_filter = [
        'house_type',
        'house_style',
        'design_style',
        'lot_classification',
        'zoning_type',
        'is_active',
        'is_sold',      
        'created_at'
    ]
    search_fields = [
        'project_title',
        'designer__first_name',
        'designer__last_name',
        'designer__email',
        'sold_to__first_name', 
        'sold_to__last_name'   
    ]
    list_editable = ['is_active', 'is_sold']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at', 'sold_to', 'sold_date']
    fieldsets = (
        ('Basic Information', {
            'fields': (
                'designer',
                'project_title',
                'cover_images', # 🔧 FIXED: Changed from cover_image to cover_images
                'design_file',
                'is_active'
            )
        }),
        ('Sale Information', {
            'fields': (
                'is_sold',
                'sold_to',
                'sold_date'
            ),
            'description': 'Information about the client who purchased this design. Automatically updated upon approval.'
        }),
        ('Design Specifications', {
            'fields': (
                'house_type',
                'house_style', # 🔧 NEW
                'design_style',
                'num_storeys',
                'num_rooms',
                'floor_area'
            )
        }),
        ('New Form Fields (JSON)', {
            'fields': (
                'spatial_requirements', # 🔧 NEW
                'design_preferences'     # 🔧 NEW
            ),
            'description': 'Array fields for new form selections (stored as JSON strings in the database).'
        }),
        ('Pricing & Budget', {
            'fields': (
                'price_min',
                'price_max',
                'budget_min',
                'budget_max'
            ),
            'description': 'Design Price is what the client pays for the pre-made design files. Budget is the estimated construction cost.'
        }),
        ('Lot Information', {
            'fields': (
                'lot_area_min',
                'lot_area_max',
                'lot_classification',
                'terrain_types',
                'zoning_type'
            )
        }),
        ('Timestamps', {
            'fields': (
                'created_at',
                'updated_at'
            ),
            'classes': ('collapse',)
        })
    )
    
    @admin.display(description='Design Price')
    def price_range(self, obj):
        if obj.price_min and obj.price_max:
            return f"₱{obj.price_min:,.0f} - ₱{obj.price_max:,.0f}"
        elif obj.price_min:
            return f"From ₱{obj.price_min:,.0f}"
        elif obj.price_max:
            return f"Up to ₱{obj.price_max:,.0f}"
        return "Not specified"

    @admin.display(description='Est. Construction Budget')
    def budget_range(self, obj):
        if obj.budget_min and obj.budget_max:
            return f"₱{obj.budget_min:,.0f} - ₱{obj.budget_max:,.0f}"
        elif obj.budget_min:
            return f"From ₱{obj.budget_min:,.0f}"
        elif obj.budget_max:
            return f"Up to ₱{obj.budget_max:,.0f}"
        return "Not specified"


@admin.register(DesignPurchase)
class DesignPurchaseAdmin(admin.ModelAdmin):
    list_display = ['id', 'design', 'client', 'price_offered', 'status', 'created_at']
    list_filter = ['status', 'created_at', 'design__designer']
    search_fields = ['design__project_title', 'client__first_name', 'client__last_name', 'client__email']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Purchase Details', {
            'fields': ('design', 'client', 'status'),
            'description': 'Core information about the purchase request.'
        }),
        ('Offer Details', {
            'fields': ('price_offered', 'message'),
            'description': 'The price the client offered and any additional notes they provided.'
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

@admin.register(DesignerProposal)
class DesignerProposalAdmin(admin.ModelAdmin):
    list_display = ['id', 'project_title', 'designer_name', 'status', 'created_at']
    list_filter = ['status', 'created_at', 'designer']
    search_fields = ['request__project_title', 'designer__first_name', 'designer__last_name', 'designer__username']
    readonly_fields = ['created_at']
    
    fieldsets = (
        ('Proposal Details', {
            'fields': ('request', 'designer', 'proposal_message'),
            'description': 'Details about the designer and their proposal for this specific request.'
        }),
        ('Status', {
            'fields': ('status',),
            'description': 'Current state of the proposal. (Note: Approving/Rejecting here does not trigger frontend notifications, use the client app for that).'
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )

    @admin.display(description='Project Title', ordering='request__project_title')
    def project_title(self, obj):
        return obj.request.project_title

    @admin.display(description='Designer', ordering='designer__username')
    def designer_name(self, obj):
        return f"{obj.designer.first_name} {obj.designer.last_name} ({obj.designer.username})"