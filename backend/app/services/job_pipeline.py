
from app.services.job_information_extractor import (
    extract_job_information,
    JobExtractionResult,
)
from app.services.job_data_processor import process_job_data

def process_job_pipeline(
    title: str,
    description: str,
    requirements: str | None = None,
) -> JobExtractionResult:
    """
    Complete job processing pipeline.

    Step 1: Extract structured information using Groq.
    Step 2: Clean and normalize the extracted information.
    Step 3: Return the processed job data.
    """

    # Step 1: Job information extraction
    extracted_job = extract_job_information(
        title=title,
        description=description,
        requirements=requirements,
    )

    # Step 2: Job data processing
    processed_job = process_job_data(extracted_job)

    # Step 3: Return cleaned structured data
    return processed_job