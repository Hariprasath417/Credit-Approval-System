import os
from django.core.management.base import BaseCommand
from api.tasks import ingest_customer_data, ingest_loan_data

class Command(BaseCommand):
    help = 'Starts the background ingestion of customer and loan data.'

    def handle(self, *args, **options):
        # Define the base directory for the data folder
        data_dir = os.path.join(os.getcwd(), 'data')

        # Define the full paths using the correct .xlsx extension and data/ folder
        customer_file = os.path.join(data_dir, 'customer_data.xlsx')
        loan_file = os.path.join(data_dir, 'loan_data.xlsx')
        
        # Check if data directory and files exist before queuing (optional but helpful)
        if not os.path.isdir(data_dir):
            self.stdout.write(self.style.ERROR(f"Error: Data directory not found at {data_dir}. Please create it and place your .xlsx files inside."))
            return
        
        if not os.path.exists(customer_file):
            self.stdout.write(self.style.ERROR(f"Error: Customer file not found at {customer_file}."))
            return

        if not os.path.exists(loan_file):
            self.stdout.write(self.style.ERROR(f"Error: Loan file not found at {loan_file}."))
            return
        
        self.stdout.write(self.style.NOTICE(f"Starting customer data ingestion for: {customer_file}"))
        ingest_customer_data.delay(customer_file)

        self.stdout.write(self.style.NOTICE(f"Starting loan data ingestion for: {loan_file}"))
        ingest_loan_data.delay(loan_file)

        self.stdout.write(self.style.SUCCESS('Ingestion tasks successfully queued to Celery worker.'))
