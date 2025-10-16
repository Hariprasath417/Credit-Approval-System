# api/utils.py
import math
from datetime import date
from .models import Loan

def calculate_monthly_installment(loan_amount, annual_interest_rate, tenure_months):
    """
    Calculates the monthly installment (EMI) using the compound interest formula.
    EMI = [P x R x (1+R)^N] / [(1+R)^N-1]
    Where P = Principal (Loan Amount)
          R = Monthly Interest Rate (Annual Rate / 12 / 100)
          N = Tenure (Months)
    """
    if annual_interest_rate <= 0:
        # Simple division for 0% interest rate (shouldn't happen in real systems)
        return round(loan_amount / tenure_months, 2)
        
    monthly_rate = (annual_interest_rate / 12) / 100
    
    # Formula components
    power_factor = (1 + monthly_rate) ** tenure_months
    
    # EMI Calculation
    emi = loan_amount * monthly_rate * power_factor / (power_factor - 1)
    
    return round(emi, 2)

def calculate_customer_score(customer_id):
    """
    Calculates the Credit Score and determines the appropriate interest rate.
    
    Score Logic:
    1. Loans taken in the past (count)
    2. Number of EMIs paid on time
    3. Current loan activity (no defaults in the last 6 months)
    4. Current Loan amount / Approved Limit
    """
    try:
        from .models import Customer
        customer = Customer.objects.get(customer_id=customer_id)
    except Customer.DoesNotExist:
        return 0, 15.0 # Default poor score/high rate

    # --- 1. Total Past Loans ---
    all_loans = Loan.objects.filter(customer=customer)
    total_loans = all_loans.count()

    # --- 2. EMIs on Time Ratio ---
    if total_loans > 0:
        total_emis = sum(loan.tenure for loan in all_loans)
        total_emis_paid = sum(loan.emis_paid_on_time for loan in all_loans)
        on_time_ratio = total_emis_paid / total_emis if total_emis else 0
    else:
        on_time_ratio = 1.0 # Perfect history

    # --- 3. Current Debt Ratio ---
    current_debt_ratio = customer.current_debt / customer.approved_limit if customer.approved_limit else 1.0

    # --- 4. Number of past loans with no defaults ---
    # Simplified to count the number of active/past loans where EMIs paid on time is >= 50%
    good_loans = all_loans.filter(emis_paid_on_time__gte=models.F('tenure') / 2).count()
    
    # Simplified Score logic (0-100)
    score = (on_time_ratio * 30) + (good_loans * 10) + ((1 - current_debt_ratio) * 60)
    score = max(0, min(100, score)) # Clamp between 0 and 100

    # Interest Rate Logic
    if score > 80:
        corrected_rate = 8.0 # Best rate
    elif score > 60:
        corrected_rate = 10.0
    elif score > 40:
        corrected_rate = 12.0
    elif score > 20:
        corrected_rate = 14.0
    else:
        corrected_rate = 18.0 # High rate

    return score, corrected_rate


def check_loan_eligibility(customer, loan_amount, interest_rate, tenure):
    """
    Core eligibility and risk assessment function.
    """
    # 1. Total Monthly EMI for existing active loans
    active_loans = Loan.objects.filter(customer=customer, is_active=True)
    total_existing_emi = sum(loan.monthly_installment for loan in active_loans)
    
    # 2. Monthly EMI for the new loan (using the requested rate)
    new_loan_emi = calculate_monthly_installment(loan_amount, interest_rate, tenure)
    
    # 3. Total EMI (Existing + New)
    total_new_emi = total_existing_emi + new_loan_emi
    
    # 4. Monthly Income vs. Total EMI (DTI)
    monthly_income = customer.monthly_salary
    
    # Check 1: Debt-to-Income (DTI) - Total EMI should not exceed 50% of monthly income
    is_approved = (total_new_emi <= monthly_income * 0.50)
    
    # Check 2: Credit Score and Corrected Rate
    score, corrected_rate = calculate_customer_score(customer.customer_id)
    
    # Determine Final Rate (if corrected rate is higher, use the higher one)
    final_rate = max(interest_rate, corrected_rate)
    
    if final_rate > 17.0 and final_rate > interest_rate:
        # If the corrected rate is too high (>17) and higher than requested, reject
        is_approved = False
        
    # Recalculate EMI with final rate (for the response)
    if is_approved:
        approved_monthly_installment = calculate_monthly_installment(loan_amount, final_rate, tenure)
    else:
        approved_monthly_installment = 0.0
        
    # Prepare Eligibility Response
    eligibility_data = {
        'customer_id': customer.customer_id,
        'loan_approved': is_approved,
        'interest_rate': final_rate,
        'tenure': tenure,
        'monthly_installment': approved_monthly_installment,
        'rejection_reason': "High Debt-to-Income Ratio." if not (total_new_emi <= monthly_income * 0.50) and not is_approved else "High Risk Profile." if not is_approved else "N/A"
    }

    # Apply tiered rate correction logic if approved
    if is_approved and interest_rate < corrected_rate:
        if corrected_rate <= 10.0:
            eligibility_data['interest_rate'] = 10.0
        elif corrected_rate <= 12.0:
            eligibility_data['interest_rate'] = 12.0
        elif corrected_rate <= 13.0:
            eligibility_data['interest_rate'] = 13.0
        else:
            eligibility_data['interest_rate'] = corrected_rate
            
        # Recalculate EMI with the final corrected/tier rate
        final_approved_rate = eligibility_data['interest_rate']
        eligibility_data['monthly_installment'] = calculate_monthly_installment(loan_amount, final_approved_rate, tenure)

    # Final check on approval
    if not is_approved:
        eligibility_data['interest_rate'] = interest_rate
        eligibility_data['tenure'] = tenure
        eligibility_data['monthly_installment'] = "Loan not approved (string)"
        eligibility_data['loan_approved'] = False
        
    return eligibility_data