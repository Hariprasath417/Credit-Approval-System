from django.urls import path
from .views import (
    CustomerRegisterView, LoanEligibilityView, CreateLoanView, 
    ViewLoanDetailView, ViewCustomerLoansView, IngestDataView # <-- ADDED IngestDataView here
)

urlpatterns = [
    # API endpoints
    path('register', CustomerRegisterView.as_view(), name='register-customer'),
    path('check-eligibility', LoanEligibilityView.as_view(), name='check-eligibility'),
    path('create-loan', CreateLoanView.as_view(), name='create-loan'),
    path('view-loan/<int:loan_id>', ViewLoanDetailView.as_view(), name='view-loan-detail'),
    path('view-loans/<int:customer_id>', ViewCustomerLoansView.as_view(), name='view-customer-loans'),
    
    # Utility path to trigger ingestion (for development/testing)
    path('ingest', IngestDataView.as_view(), name='ingest-data'),
]