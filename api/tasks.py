import pandas as pd
from celery import shared_task
from django.db import transaction
from .models import Customer, Loan
from .utils import calculate_monthly_installment
from datetime import datetime

# --- Configuration Constants (Assuming files are in the root /app directory) ---
CUSTOMER_FILE_PATH = 'customer_data.xlsx'
LOAN_FILE_PATH = 'loan_data.xlsx'

@shared_task
def ingest_customer_data(file_path):
    """Ingests customer data from an Excel file."""
    print(f"--- Starting customer data ingestion from {file_path} ---")
    try:
        # Use pd.read_excel since files are confirmed to be .xlsx
        df = pd.read_excel(file_path)
    except FileNotFoundError:
        return f"Error: Customer file not found at {file_path}"
    except Exception as e:
        return f"Error reading customer file: {e}"

    with transaction.atomic():
        # Reset current_debt for all customers before processing loans to ensure correct calculation later
        # However, for initial setup, we only create/update. Loan ingestion will update debt.
        
        for index, row in df.iterrows():
            # Calculate approved_limit: 36 * monthly_salary
            approved_limit = row['Monthly Salary'] * 36
            
            Customer.objects.update_or_create(
                customer_id=row['Customer ID'],
                defaults={
                    'first_name': row['First Name'],
                    'last_name': row['Last Name'],
                    'age': row['Age'],
                    'phone_number': row['Phone Number'],
                    'monthly_salary': row['Monthly Salary'],
                    'approved_limit': approved_limit,
                    'current_debt': 0 # Initialize/reset debt before loan data updates it
                }
            )
    print(f"--- Completed customer data ingestion ---")
    return f"Successfully ingested {df.shape[0]} customer records."

@shared_task
def ingest_loan_data(file_path):
    """Ingests loan data from an Excel file and updates customer debt."""
    print(f"--- Starting loan data ingestion from {file_path} ---")
    try:
        # Use pd.read_excel since files are confirmed to be .xlsx
        df = pd.read_excel(file_path)
    except FileNotFoundError:
        return f"Error: Loan file not found at {file_path}"
    except Exception as e:
        return f"Error reading loan file: {e}"

    total_customers_updated = 0
    
    with transaction.atomic():
        # Reset all customers' current debt before processing loans to get an accurate total
        Customer.objects.all().update(current_debt=0)

        for index, row in df.iterrows():
            try:
                customer = Customer.objects.get(customer_id=row['Customer ID'])
            except Customer.DoesNotExist:
                # Skip if customer doesn't exist (Data integrity issue)
                continue

            # Calculate Monthly Installment (EMI) if not provided, or ensure consistency
            loan_amount = row['Loan Amount']
            tenure = row['Tenure']
            interest_rate = row['Interest Rate']
            
            # Use provided Monthly payment or calculate it
            monthly_installment = row.get('Monthly payment')
            if pd.isna(monthly_installment):
                 monthly_installment = calculate_monthly_installment(loan_amount, interest_rate, tenure)

            # Dates
            date_of_approval = pd.to_datetime(row['Date of Approval']).date() if not pd.isna(row['Date of Approval']) else None
            end_date = pd.to_datetime(row['End Date']).date() if not pd.isna(row['End Date']) else None
            
            # Check if loan is active (end date is in the future or null/missing)
            is_active = (end_date is None) or (end_date >= datetime.now().date())
            
            loan, created = Loan.objects.update_or_create(
                loan_id=row['Loan ID'],
                defaults={
                    'customer': customer,
                    'loan_amount': loan_amount,
                    'tenure': tenure,
                    'interest_rate': interest_rate,
                    'monthly_installment': monthly_installment,
                    'emis_paid_on_time': row['EMIs paid on Time'],
                    'date_of_approval': date_of_approval,
                    'end_date': end_date,
                    'is_active': is_active
                }
            )
            
            # Update customer debt for active loans
            if is_active:
                remaining_emis = tenure - row['EMIs paid on Time']
                # Add the remaining principal (approximated by remaining EMIs * Monthly Installment)
                customer.current_debt += monthly_installment * remaining_emis
                customer.save(update_fields=['current_debt'])
                total_customers_updated += 1
            
    print(f"--- Completed loan data ingestion, {total_customers_updated} customers updated ---")
    return f"Successfully ingested {df.shape[0]} loan records."

@shared_task
def ingest_data_task():
    """
    Main Celery task required by api/views.py. It sequentially calls the
    customer and loan data ingestion tasks.
    """
    print("\n==============================================")
    print("--- Starting Full Data Ingestion Workflow ---")
    print("==============================================\n")

    # 1. Ingest Customer Data
    customer_result = ingest_customer_data(CUSTOMER_FILE_PATH)
    print(f"Customer Ingestion Result: {customer_result}")
    
    # 2. Ingest Loan Data (only if customer ingestion was successful)
    if not customer_result.startswith("Error"):
        loan_result = ingest_loan_data(LOAN_FILE_PATH)
        print(f"Loan Ingestion Result: {loan_result}")
        
        print("\n==============================================")
        print("--- Full Data Ingestion Workflow Finished ---")
        print("==============================================\n")
        return f"Full Ingestion Summary: Customer Data: {customer_result} | Loan Data: {loan_result}"
    else:
        print("\n==============================================")
        print("--- Full Ingestion Workflow Failed ---")
        print("==============================================\n")
        return f"Full Ingestion Failed: {customer_result}"
