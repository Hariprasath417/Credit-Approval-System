# api/models.py
from django.db import models
from django.utils import timezone

class Customer(models.Model):
    # Customer ID from the provided data is the primary key for new customers
    customer_id = models.AutoField(primary_key=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=15, unique=True)
    monthly_salary = models.IntegerField()
    approved_limit = models.IntegerField(default=0) # Calculated as 36 * monthly_salary
    current_debt = models.FloatField(default=0.0)
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.customer_id})"

class Loan(models.Model):
    # The loan_id will be an auto-generated primary key
    loan_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='loans')
    loan_amount = models.FloatField()
    tenure = models.IntegerField()
    interest_rate = models.FloatField()
    monthly_installment = models.FloatField()
    emis_paid_on_time = models.IntegerField(default=0)
    date_of_approval = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    
    # Status field to check if the loan is current/approved
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Loan {self.loan_id} for Customer {self.customer_id}"

    def repayments_left(self):
        # A simple calculation for active loans
        if self.is_active:
            return self.tenure - self.emis_paid_on_time
        return 0