from django.urls import path
from .views import (
    ClientDashboardView, 
    DesignRequestListView, 
    DesignRequestCreateView, 
    DesignRequestDetailView,
    DesignerProjectsListView,
    UnreadNotificationCountView,
    MarkNotificationsReadView,
    NotificationListView,
    MarkSingleNotificationReadView,
    DesignerDashboardView,
    AvailableRequestsListView,
    UploadDesignView,
    ClientDesignActionView,
    CancelProjectView,
    ApproveCancellationView,
    ReopenRequestView,
    ConversationListView,
    MessageListView,
    SendMessageView,
    MarkMessagesReadView,
    UnreadMessageCountView,
    AdminDashboardView,
    AdminUserListView,
    AdminUserVerificationView,
    AdminProjectsListView,
    ExportReportView,
    AppSettingsView,
    PublicAppSettingsView,
    PreMadeDesignListView, 
    PreMadeDesignDetailView,
    DesignerPreMadeDesignListView, 
    DesignerPreMadeDesignDetailView, 
    UsePreMadeDesignView,
    RequestDesignPurchaseView,
    DesignerPendingPurchasesView,
    ApproveDesignPurchaseView,
    ClientApprovedPurchasesView,
    CreateProjectFromPurchaseView,
    ProjectImageUploadView,
    DesignerProposeView,
    ClientViewProposalsView,
    ClientApproveProposalView,
)

urlpatterns = [
    # Client Routes
    path('client/dashboard/', ClientDashboardView.as_view(), name='client_dashboard'),
    path('client/requests/', DesignRequestListView.as_view(), name='client_requests_list'),
    path('client/requests/create/', DesignRequestCreateView.as_view(), name='client_request_create'),
    path('client/requests/<int:pk>/', DesignRequestDetailView.as_view(), name='client_request_detail'),
    path('client/requests/<int:pk>/design-action/', ClientDesignActionView.as_view(), name='client_design_action'),
    path('client/requests/<int:pk>/reopen/', ReopenRequestView.as_view(), name='client_reopen_request'),

    # Designer Routes
    path('designer/dashboard/', DesignerDashboardView.as_view(), name='designer_dashboard'),
    path('designer/available-requests/', AvailableRequestsListView.as_view(), name='designer_available_requests'),
    path('designer/requests/<int:pk>/upload/', UploadDesignView.as_view(), name='designer_upload_design'),
    path('designer/my-projects/', DesignerProjectsListView.as_view(), name='designer_my_projects'),

    # Shared Project Actions
    path('projects/<int:pk>/cancel/', CancelProjectView.as_view(), name='cancel_project'),
    path('projects/<int:pk>/approve-cancellation/', ApproveCancellationView.as_view(), name='approve_cancellation'),

    # Admin Routes
    path('admin/dashboard/', AdminDashboardView.as_view(), name='admin-dashboard'),
    path('admin/users/', AdminUserListView.as_view(), name='admin-users'),
    path('admin/users/<int:user_id>/verify/', AdminUserVerificationView.as_view(), name='admin-user-verify'),
    path('admin/projects/', AdminProjectsListView.as_view(), name='admin-projects'),
    path('admin/reports/<str:report_type>/', ExportReportView.as_view(), name='admin-report-export'),
    path('admin/settings/', AppSettingsView.as_view(), name='admin-settings'),

    # Chat Routes
    path('chat/conversations/', ConversationListView.as_view(), name='conversation_list'),
    path('chat/messages/<int:user_id>/', MessageListView.as_view(), name='message_list'),
    path('chat/send/', SendMessageView.as_view(), name='send_message'),
    path('chat/mark-read/<int:user_id>/', MarkMessagesReadView.as_view(), name='mark_messages_read'),
    path('chat/unread-count/', UnreadMessageCountView.as_view(), name='unread_message_count'),

    # Notification Routes
    path('notifications/', NotificationListView.as_view(), name='notification_list'),
    path('notifications/unread-count/', UnreadNotificationCountView.as_view(), name='unread_notification_count'),
    path('notifications/mark-read/', MarkNotificationsReadView.as_view(), name='mark_notifications_read'),
    path('notifications/<int:notification_id>/mark-read/', MarkSingleNotificationReadView.as_view(), name='mark_single_notification_read'),

    path('public-settings/', PublicAppSettingsView.as_view(), name='public-settings'),

    # Pre-made Designs (Client browsing)
    path('designs/', PreMadeDesignListView.as_view(), name='premade-design-list'),
    path('designs/<int:pk>/', PreMadeDesignDetailView.as_view(), name='premade-design-detail'),
    
    # Pre-made Designs (Designer management)
    path('designer/designs/', DesignerPreMadeDesignListView.as_view(), name='designer-premade-design-list'),
    path('designer/designs/<int:pk>/', DesignerPreMadeDesignDetailView.as_view(), name='designer-premade-design-detail'),
    path('designs/<int:pk>/use/', UsePreMadeDesignView.as_view(), name='use-premade-design'),

    # Design Purchase Routes
    path('designs/<int:pk>/request-purchase/', RequestDesignPurchaseView.as_view(), name='request-design-purchase'),
    path('designer/purchase-requests/', DesignerPendingPurchasesView.as_view(), name='designer-purchase-requests'),
    path('designer/purchase-requests/<int:pk>/approve/', ApproveDesignPurchaseView.as_view(), name='approve-design-purchase'),
    path('client/approved-purchases/', ClientApprovedPurchasesView.as_view(), name='client-approved-purchases'),
    path('client/purchases/<int:pk>/create-project/', CreateProjectFromPurchaseView.as_view(), name='create-project-from-purchase'),

    # Project & Design Image Upload Route
    path('upload-project-image/', ProjectImageUploadView.as_view(), name='upload_project_image'),

    # Proposal Routes
    path('client/requests/<int:pk>/proposals/', ClientViewProposalsView.as_view(), name='client_view_proposals'),
    path('client/requests/<int:pk>/proposals/<int:proposal_id>/approve/', ClientApproveProposalView.as_view(), name='client_approve_proposal'),
    path('designer/requests/<int:pk>/propose/', DesignerProposeView.as_view(), name='designer_propose'),
]