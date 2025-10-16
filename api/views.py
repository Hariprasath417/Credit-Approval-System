from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Customer, Loan
from .serializers import (
    CustomerRegistrationSerializer, LoanCheckEligibilitySerializer, 
    DetailedLoanViewSerializer, LoanViewSerializer
)
from .utils import check_loan_eligibility, calculate_monthly_installment
from datetime import date
from dateutil.relativedelta import relativedelta
# --- New Import for Data Ingestion ---
from .tasks import ingest_data_task 

# --- 1. /register API ---
class CustomerRegisterView(APIView):
    """Register a new customer."""
    def post(self, request):
        serializer = CustomerRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            customer = serializer.save()
            # The approved_limit is calculated in the serializer's create method
            return Response({
                "customer_id": customer.customer_id,
                "first_name": customer.first_name,
                "last_name": customer.last_name,
                "monthly_salary": customer.monthly_salary,
                "approved_limit": customer.approved_limit,
                "phone_number": customer.phone_number
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# --- 2. /check-eligibility API ---
class LoanEligibilityView(APIView):
    """Check loan eligibility and suggest interest rate."""
    def post(self, request):
        serializer = LoanCheckEligibilitySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        try:
            customer = Customer.objects.get(customer_id=data['customer_id'])
        except Customer.DoesNotExist:
            return Response({"error": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        eligibility_data = check_loan_eligibility(
            customer, 
            data['loan_amount'], 
            data['interest_rate'], 
            data['tenure']
        )
        
        return Response({
            "customer_id": eligibility_data['customer_id'],
            "loan_approved": eligibility_data['loan_approved'],
            "corrected_interest_rate": eligibility_data['interest_rate'],
            "tenure": eligibility_data['tenure'],
            "monthly_installment": eligibility_data['monthly_installment']
        }, status=status.HTTP_200_OK)

# --- 3. /create-loan API ---
class CreateLoanView(APIView):
    """Create a new loan based on eligibility check."""
    def post(self, request):
        serializer = LoanCheckEligibilitySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        try:
            customer = Customer.objects.get(customer_id=data['customer_id'])
        except Customer.DoesNotExist:
            return Response({"error": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        # Re-run eligibility check
        eligibility_data = check_loan_eligibility(
            customer, 
            data['loan_amount'], 
            data['interest_rate'], 
            data['tenure']
        )
        
        if not eligibility_data['loan_approved']:
            return Response({
                "loan_id": None,
                "customer_id": eligibility_data['customer_id'],
                "loan_approved": False,
                "message": eligibility_data['rejection_reason']
            }, status=status.HTTP_200_OK)
        
        # Loan is approved, proceed to creation
        final_rate = eligibility_data['interest_rate']
        monthly_installment = eligibility_data['monthly_installment']
        
        # Calculate End Date
        start_date = date.today()
        end_date = start_date + relativedelta(months=+data['tenure'])
        
        loan = Loan.objects.create(
            customer=customer,
            loan_amount=data['loan_amount'],
            tenure=data['tenure'],
            interest_rate=final_rate,
            monthly_installment=monthly_installment,
            emis_paid_on_time=0,
            date_of_approval=start_date,
            end_date=end_date,
            is_active=True
        )
        
        # Update customer's current debt
        # We need to calculate the total outstanding debt based on the loan amount,
        # not the monthly installment times tenure, as the latter might overstate debt
        # if the monthly installment includes interest.
        customer.current_debt += data['loan_amount'] # Assuming current_debt tracks principal outstanding
        customer.save()

        return Response({
            "loan_id": loan.loan_id,
            "customer_id": customer.customer_id,
            "loan_approved": True,
            "monthly_installment": loan.monthly_installment
        }, status=status.HTTP_201_CREATED)

# --- 4. /view-loan/<loan_id> API ---
class ViewLoanDetailView(APIView):
    """View loan and customer details by loan_id."""
    def get(self, request, loan_id):
        loan = get_object_or_404(Loan.objects.select_related('customer'), loan_id=loan_id)
        
        # The assignment response body format is specific (renamed fields)
        customer_data = {
            "id": loan.customer.customer_id,
            "first_name": loan.customer.first_name,
            "last_name": loan.customer.last_name,
            "phone_number": loan.customer.phone_number,
            "age": loan.customer.age
        }
        
        response_data = {
            "loan_id": loan.loan_id,
            "customer": customer_data,
            # NOTE: Assignment incorrectly labels this as a boolean "Is the loan approved"
            "loan_amount": loan.loan_amount, 
            "interest_rate": loan.interest_rate,
            "monthly_installment": loan.monthly_installment,
            "tenure": loan.tenure
        }
        return Response(response_data, status=status.HTTP_200_OK)

# --- 5. /view-loans/customer_id API ---
class ViewCustomerLoansView(APIView):
    """View all current active loans by customer_id."""
    def get(self, request, customer_id):
        customer = get_object_or_404(Customer, customer_id=customer_id)
        
        # Filter for active loans
        loans = Loan.objects.filter(customer=customer, is_active=True)
        # Note: We are using a manual response construction below, so the serializer is not strictly necessary here, 
        # but is fine to keep in the imports.
        
        # Format the list of loan items
        response_list = []
        for loan in loans:
            response_list.append({
                "loan_id": loan.loan_id,
                # NOTE: Assignment response body incorrectly labels this as a boolean
                "loan_amount": loan.loan_amount, 
                "interest_rate": loan.interest_rate,
                "monthly_installment": loan.monthly_installment,
                "repayments_left": loan.repayments_left(),
            })
            
        return Response(response_list, status=status.HTTP_200_OK)


# --- 6. /ingest API (For Initialization) ---
class IngestDataView(APIView):
    """
    API endpoint to trigger data ingestion as a background task. 
    This should be called once after setup to populate the initial data.
    """
    def post(self, request):
        # Start the Celery task asynchronously
        ingest_data_task.delay()
        return Response(
            {"message": "Data ingestion task successfully queued. Check worker logs for status."},
            status=status.HTTP_202_ACCEPTED
        )