# api/serializers.py
from rest_framework import serializers
from .models import Customer, Loan
from .utils import calculate_monthly_installment

# --- 1. Customer Registration Serializer ---
class CustomerRegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ['first_name', 'last_name', 'phone_number', 'monthly_salary', 'approved_limit']
        # The approved_limit is set to 36 * monthly_salary as per assignment logic
        read_only_fields = ['approved_limit']

    def validate_monthly_salary(self, value):
        if value <= 0:
            raise serializers.ValidationError("Monthly salary must be a positive number.")
        return value

    def create(self, validated_data):
        validated_data['approved_limit'] = validated_data['monthly_salary'] * 36
        return Customer.objects.create(**validated_data)

# --- 2. Loan Eligibility Check Serializer ---
class LoanCheckEligibilitySerializer(serializers.Serializer):
    customer_id = serializers.IntegerField()
    loan_amount = serializers.FloatField()
    interest_rate = serializers.FloatField()
    tenure = serializers.IntegerField()

# --- 3. Loan View Serializer ---
class LoanViewSerializer(serializers.ModelSerializer):
    repayments_left = serializers.SerializerMethodField()
    
    class Meta:
        model = Loan
        fields = [
            'loan_id', 'loan_amount', 'interest_rate', 'monthly_installment', 
            'tenure', 'repayments_left'
        ]

    def get_repayments_left(self, obj):
        return obj.repayments_left()

# --- 4. Detailed Loan View Serializer ---
class DetailedLoanViewSerializer(serializers.ModelSerializer):
    customer = CustomerRegistrationSerializer(read_only=True)
    loan_approved = serializers.SerializerMethodField() # Rename loan_amount field for the response

    class Meta:
        model = Loan
        fields = [
            'loan_id', 'customer', 'loan_approved', 'interest_rate', 
            'monthly_installment', 'tenure'
        ]
        
    def get_loan_approved(self, obj):
        # Renames the field value for the required API response
        return obj.loan_amount # The assignment response body incorrectly maps 'loan_amount' to 'Is the loan approved (bool)'