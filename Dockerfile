FROM python:3.11-slim

WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY input.py .
COPY input_backup.py .
COPY config.yaml .
COPY test_data.xlsx .

# Set environment
ENV PYTHONUNBUFFERED=1

# Run validation
CMD ["python", "-c", "import input; input.main()"]
