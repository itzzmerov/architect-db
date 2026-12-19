from rest_framework import serializers
from .models import DesignRequest, Notification, Message, AppSettings, PreMadeDesign, DesignPurchase, DesignerProposal

class DesignRequestSerializer(serializers.ModelSerializer):
    client_name = serializers.SerializerMethodField()
    designer_name = serializers.SerializerMethodField()
    proposals_count = serializers.SerializerMethodField()
    has_my_proposal = serializers.SerializerMethodField()
    
    class Meta:
        model = DesignRequest
        fields = [
            'id', 'pre_made_design', 'client', 'designer', 'project_title', 'status',
            'date_submitted', 'date_updated', 'house_type', 'house_style',
            'floor_area', 'cover_images', 'design_file', 
            'spatial_requirements', 'spatial_counts', 'design_preferences',
            'lot_area', 'lot_images',
            'location_address', 'latitude', 'longitude', 'lot_classification',
            'terrain_type', 'zoning_type', 'has_hoa_rules', 'hoa_rules_details',
            'design_style', 'preferred_preferences', 'additional_notes',
            'budget_min', 'budget_max', 'target_completion_date',
            'designer_proposal', 'cancellation_reason', 'is_hidden',
            'client_name', 'designer_name', 'proposals_count', 'has_my_proposal'
        ]
        read_only_fields = ['client', 'designer', 'date_submitted', 'date_updated', 'status']

    def get_client_name(self, obj):
        return f"{obj.client.first_name} {obj.client.last_name}"

    def get_designer_name(self, obj):
        if obj.designer:
            return f"{obj.designer.first_name} {obj.designer.last_name}"
        return "Unassigned"

    def get_proposals_count(self, obj):
        return obj.proposals.filter(status='pending').count()

    def get_has_my_proposal(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        user = request.user
        if obj.designer == user:
            return True
        if getattr(user, 'role', '') == 'designer':
            return DesignerProposal.objects.filter(request=obj, designer=user).exists()
        return False


class DesignerProposalSerializer(serializers.ModelSerializer):
    designer_name = serializers.SerializerMethodField()
    designer_profile_picture = serializers.SerializerMethodField()
    
    class Meta:
        model = DesignerProposal
        fields = ['id', 'designer', 'designer_name', 'designer_profile_picture', 'proposal_message', 'status', 'created_at']
        
    def get_designer_name(self, obj):
        return f"{obj.designer.first_name} {obj.designer.last_name}"
        
    def get_designer_profile_picture(self, obj):
        return obj.designer.profile_picture

class DesignRequestListSerializer(serializers.ModelSerializer):
    client_name = serializers.SerializerMethodField()
    designer_name = serializers.SerializerMethodField()
    proposals_count = serializers.SerializerMethodField()
    has_my_proposal = serializers.SerializerMethodField()
    cover_image = serializers.SerializerMethodField() # For backward compatibility in list views

    class Meta:
        model = DesignRequest
        fields = [
            'id', 'project_title', 'status', 'date_submitted',
            'client_name', 'designer_name', 'designer', 'cover_image',
            'house_type', 'floor_area', 'location_address', 'budget_min', 'budget_max',
            'proposals_count', 'has_my_proposal', 'pre_made_design',
            'design_file', 'is_hidden'
        ]

    def get_cover_image(self, obj):
        if obj.cover_images and len(obj.cover_images) > 0:
            return obj.cover_images[0]
        return None

    def get_client_name(self, obj):
        return f"{obj.client.first_name} {obj.client.last_name}"

    def get_designer_name(self, obj):
        if obj.designer:
            return f"{obj.designer.first_name} {obj.designer.last_name}"
        return "Unassigned"

    def get_proposals_count(self, obj):
        return obj.proposals.filter(status='pending').count()

    def get_has_my_proposal(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        user = request.user
        if obj.designer == user:
            return True
        if getattr(user, 'role', '') == 'designer':
            return DesignerProposal.objects.filter(request=obj, designer=user).exists()
        return False

class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'message', 'is_read', 'created_at']

class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    receiver_name = serializers.SerializerMethodField()
    sender_profile_picture = serializers.SerializerMethodField()
    receiver_profile_picture = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ['id', 'sender', 'receiver', 'content', 'timestamp', 'is_read', 
                  'sender_name', 'receiver_name', 'sender_profile_picture', 'receiver_profile_picture']

    def get_sender_name(self, obj):
        return f"{obj.sender.first_name} {obj.sender.last_name}"

    def get_receiver_name(self, obj):
        return f"{obj.receiver.first_name} {obj.receiver.last_name}"

    # FIX: profile_picture is a URLField (string), not ImageField, so no .url needed
    def get_sender_profile_picture(self, obj):
        return obj.sender.profile_picture  # Already a string/URL

    def get_receiver_profile_picture(self, obj):
        return obj.receiver.profile_picture  # Already a string/URL


class ConversationSerializer(serializers.Serializer):
    other_user_id = serializers.IntegerField()
    other_user_name = serializers.CharField()
    other_user_profile_picture = serializers.CharField(allow_null=True)
    last_message = serializers.CharField()
    last_message_time = serializers.DateTimeField()
    unread_count = serializers.IntegerField()

class AppSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppSettings
        fields = '__all__'

class PreMadeDesignSerializer(serializers.ModelSerializer):
    designer_name = serializers.SerializerMethodField()
    designer_profile_picture = serializers.SerializerMethodField()
    sold_to_name = serializers.SerializerMethodField()
    
    # Human-readable labels
    house_type_display = serializers.CharField(source='get_house_type_display', read_only=True)
    house_style_display = serializers.CharField(source='get_house_style_display', read_only=True)
    design_style_display = serializers.CharField(source='get_design_style_display', read_only=True) # 🔧 DECLARED
    lot_classification_display = serializers.CharField(source='get_lot_classification_display', read_only=True)
    zoning_type_display = serializers.CharField(source='get_zoning_type_display', read_only=True)
    
    class Meta:
        model = PreMadeDesign
        fields = [
            'id', 'designer', 'designer_name', 'designer_profile_picture',
            'project_title', 'cover_images', 'design_file',
            'house_type', 'house_type_display',
            'house_style', 'house_style_display',
            'design_style', 'design_style_display', # 🔧 ADDED HERE
            'floor_area', 'budget_min', 'budget_max',
            'price_min', 'price_max',
            'lot_area_min', 'lot_area_max',
            'lot_classification', 'lot_classification_display',
            'terrain_types',
            'zoning_type', 'zoning_type_display',
            'spatial_requirements',
            'spatial_counts',
            'design_preferences',
            'is_active', 'is_sold', 'sold_to_name', 'sold_date',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['designer', 'created_at', 'updated_at', 'is_sold', 'sold_to_name', 'sold_date']
    
    def get_designer_name(self, obj):
        return f"{obj.designer.first_name} {obj.designer.last_name}"
    
    def get_designer_profile_picture(self, obj):
        return obj.designer.profile_picture
        
    def get_sold_to_name(self, obj):
        if obj.sold_to:
            return f"{obj.sold_to.first_name} {obj.sold_to.last_name}"
        return None

class DesignPurchaseSerializer(serializers.ModelSerializer):
    client_name = serializers.SerializerMethodField()
    client_profile_picture = serializers.SerializerMethodField()
    design_title = serializers.CharField(source='design.project_title', read_only=True)
    cover_image = serializers.SerializerMethodField() # Backward compat
    
    designer_id = serializers.IntegerField(source='design.designer.id', read_only=True)
    designer_name = serializers.SerializerMethodField()
    
    house_type = serializers.CharField(source='design.house_type', read_only=True)
    house_type_display = serializers.CharField(source='design.get_house_type_display', read_only=True)
    house_style = serializers.CharField(source='design.house_style', read_only=True)
    house_style_display = serializers.CharField(source='design.get_house_style_display', read_only=True)
    floor_area = serializers.FloatField(source='design.floor_area', read_only=True)
    
    design_style = serializers.CharField(source='design.design_style', read_only=True)
    design_style_display = serializers.CharField(source='design.get_design_style_display', read_only=True)
    
    spatial_requirements = serializers.JSONField(source='design.spatial_requirements', read_only=True)
    spatial_counts = serializers.JSONField(source='design.spatial_counts', read_only=True)
    design_preferences = serializers.JSONField(source='design.design_preferences', read_only=True)
    
    lot_classification = serializers.CharField(source='design.lot_classification', read_only=True)
    lot_classification_display = serializers.CharField(source='design.get_lot_classification_display', read_only=True)
    terrain_types = serializers.JSONField(source='design.terrain_types', read_only=True)
    zoning_type = serializers.CharField(source='design.zoning_type', read_only=True)
    zoning_type_display = serializers.CharField(source='design.get_zoning_type_display', read_only=True)
    
    lot_area_min = serializers.FloatField(source='design.lot_area_min', read_only=True)
    lot_area_max = serializers.FloatField(source='design.lot_area_max', read_only=True)
    budget_min = serializers.FloatField(source='design.budget_min', read_only=True)
    budget_max = serializers.FloatField(source='design.budget_max', read_only=True)
    
    class Meta:
        model = DesignPurchase
        fields = [
            'id', 'design', 'design_title', 'cover_image',
            'client', 'client_name', 'client_profile_picture',
            'designer_id', 'designer_name',
            'house_type', 'house_type_display', 'house_style', 'house_style_display', 
            'floor_area',
            'design_style', 'design_style_display',
            'spatial_requirements', 'spatial_counts', 'design_preferences',
            'lot_classification', 'lot_classification_display',
            'terrain_types',
            'zoning_type', 'zoning_type_display',
            'lot_area_min', 'lot_area_max', 'budget_min', 'budget_max',
            'price_offered', 'message', 'status', 'created_at'
        ]
        read_only_fields = ['client', 'status', 'created_at']

    def get_cover_image(self, obj):
        if obj.design.cover_images and len(obj.design.cover_images) > 0:
            return obj.design.cover_images[0]
        return None
        
    def get_client_name(self, obj):
        return f"{obj.client.first_name} {obj.client.last_name}"
        
    def get_client_profile_picture(self, obj):
        return obj.client.profile_picture
        
    def get_designer_name(self, obj):
        return f"{obj.design.designer.first_name} {obj.design.designer.last_name}"
