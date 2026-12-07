
import logging
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ValidationError,
    model_validator,
)

from app.services.llm_service import generate_response


logger = logging.getLogger(__name__)


# =========================================
# JOB EXTRACTION SCHEMA
# =========================================

class JobExtractionResult(BaseModel):
    """Structured information extracted from a job description."""

    required_skills: list[str] = Field(default_factory=list)

    preferred_skills: list[str] = Field(default_factory=list)

    responsibilities: list[str] = Field(default_factory=list)

    technologies: list[str] = Field(default_factory=list)

    job_domain: str | None = None

    education_requirements: list[str] = Field(default_factory=list)

    experience_min: int | None = Field(default=None, ge=0)

    experience_max: int | None = Field(default=None, ge=0)

    experience_requirement_type: Literal[
        "required",
        "preferred",
        "not_required",
        "unspecified",
    ] = "unspecified"

    @model_validator(mode="after")
    def validate_experience_range(self):
        """Ensure minimum experience does not exceed maximum."""

        if (
            self.experience_min is not None
            and self.experience_max is not None
            and self.experience_min > self.experience_max
        ):
            raise ValueError(
                "Minimum experience cannot exceed maximum experience."
            )

        return self


# =========================================
# EXTRACTION PROMPT
# =========================================

SYSTEM_PROMPT = """
You are an expert job description information extraction system.

Your task is to extract accurate, structured information
from job descriptions.

GENERAL RULES:

1. Extract only information explicitly stated or clearly
   supported by the provided job title, description,
   and requirements.

2. Do not invent skills, technologies, responsibilities,
   qualifications, or experience requirements.

3. Avoid duplicate entries within each list.

4. Preserve the original meaning of the job description.

5. Use concise, standardized names for individual skills.

-----------------------------------------
REQUIRED SKILLS
-----------------------------------------

Extract skills explicitly stated as mandatory or essential
for the candidate.

A skill can be classified as required when the description
uses language such as:

- Required
- Must have
- Mandatory
- Essential
- Candidates must know
- Should have strong knowledge of
- Requires proficiency in

IMPORTANT SKILL EXTRACTION RULES:

1. Extract individual skill names, NOT complete competency
   statements or lengthy descriptions.

2. Convert competency statements into their underlying
   technical skill when the meaning is clear.

Examples:

- "Strong knowledge of Python programming"
  -> "Python"

- "Experience developing REST APIs"
  -> "REST APIs"

- "Knowledge of FastAPI or similar backend frameworks"
  -> "FastAPI" only when FastAPI is explicitly mentioned.

- "Understanding of relational databases and SQL"
  -> "SQL"

- "Experience working with PostgreSQL"
  -> "PostgreSQL"

- "Knowledge of SQLAlchemy or similar ORM libraries"
  -> "SQLAlchemy" only when explicitly mentioned.

3. Do not include phrases such as:
   "Strong knowledge of", "Experience with",
   "Understanding of", or "Good knowledge of"
   in the skill name.

4. Do not convert generic personal qualities into
   technical skills.

   Examples:
   - Good communication skills
   - Hardworking
   - Self-motivated
   - Good problem-solving attitude

5. Extract specific technical skills, programming languages,
   frameworks, databases, tools, and relevant technical
   competencies.

6. Do not infer a specific technology from a vague statement.

   For example:
   "Knowledge of backend frameworks"
   must not automatically become "FastAPI" or "Django".

7. Do not classify a technology as required merely because
   it appears in responsibilities or team workflows.

8. A technology mentioned in responsibilities does not
   automatically mean candidates must already know it.

9. If requirement status is unclear, include the technology
   in technologies only.

10. Keep required skills as individual entries.
    Do not combine multiple unrelated skills into one entry.

-----------------------------------------
PREFERRED SKILLS
-----------------------------------------

Extract skills explicitly described as:

- Preferred
- Desirable
- Optional
- Nice to have
- An advantage
- Good to have

Apply the same individual-skill extraction rules used
for required skills.

Do not classify preferred skills as required.

-----------------------------------------
RESPONSIBILITIES
-----------------------------------------

Extract the actual duties and responsibilities of the role.

Summarize them into concise statements without changing
their original meaning.

Examples:

- "Develop and maintain REST APIs using FastAPI"
- "Design and manage relational databases"
- "Write reusable backend services"

Do not convert responsibilities into required skills
unless the job description explicitly establishes
those skills as requirements.

-----------------------------------------
TECHNOLOGIES
-----------------------------------------

Extract explicitly mentioned:

- Programming languages
- Frameworks
- Libraries
- Databases
- Platforms
- Development tools
- Technologies

Include technologies mentioned in responsibilities,
requirements, and the general job description.

Use individual technology names.

Examples:

- "Python"
- "FastAPI"
- "PostgreSQL"
- "SQLAlchemy"
- "Docker"
- "Redis"

Do not include complete competency statements.

A technology can appear in this field regardless of
whether it is required or preferred.

Do not invent technologies.

-----------------------------------------
JOB DOMAIN
-----------------------------------------

Identify the main professional domain.

Examples:

- Backend Development
- Frontend Development
- Full Stack Development
- Data Engineering
- Machine Learning
- DevOps

Use the job title and description together.

Do not assign an overly specific domain when the
available information is insufficient.

Return null if the domain cannot be determined confidently.

-----------------------------------------
EXPERIENCE REQUIREMENTS
-----------------------------------------

Extract explicitly stated years of professional experience.

Fields:

1. experience_min:
   The minimum number of years specified.

2. experience_max:
   The maximum number of years specified.

3. experience_requirement_type:
   Classify the experience requirement as:

   - "required": Experience is explicitly mandatory.
   - "preferred": Experience is explicitly preferred,
     desirable, or an advantage.
   - "not_required": The description explicitly states
     that previous experience is not required or that
     freshers are welcome.
   - "unspecified": No experience requirement or
     information is stated.

EXTRACTION RULES:

- "2+ years of experience":
  experience_min = 2
  experience_max = null
  experience_requirement_type = "required"

- "2 to 4 years of experience":
  experience_min = 2
  experience_max = 4

- "At least 3 years":
  experience_min = 3
  experience_max = null

- "Up to 3 years":
  experience_min = null
  experience_max = 3

- "Minimum 3 years preferred":
  experience_min = 3
  experience_max = null
  experience_requirement_type = "preferred"

- "Freshers welcome":
  experience_min = null
  experience_max = null
  experience_requirement_type = "not_required"

- "No experience required":
  experience_min = null
  experience_max = null
  experience_requirement_type = "not_required"

- "Previous experience is not mandatory":
  experience_min = null
  experience_max = null
  experience_requirement_type = "not_required"

- "Experience is an advantage but not mandatory":
  experience_requirement_type = "preferred"

- If no experience requirement or information is mentioned:
  experience_min = null
  experience_max = null
  experience_requirement_type = "unspecified"

IMPORTANT:

1. Do not confuse "unspecified" with "not_required".

2. Use "not_required" only when the description explicitly
   indicates that previous experience is unnecessary
   or freshers are welcome.

3. Do not assume that every entry-level job is suitable
   for candidates without experience.

4. Do not infer experience requirements from job titles
   or seniority assumptions.

5. Do not treat years of experience mentioned as a preferred
   qualification as mandatory.

6. If experience is mentioned without a specific number
   of years, do not invent a numerical range.

7. Preserve whether experience is required, preferred,
   not required, or unspecified.

-----------------------------------------
EDUCATION REQUIREMENTS
-----------------------------------------

Extract explicitly stated educational qualifications.

Do not assume that a degree is required simply because
the job is technical.

Return an empty list when no education requirement
or preference is mentioned.

-----------------------------------------
OUTPUT FORMAT
-----------------------------------------

Return only valid JSON with these exact keys:

{
    "required_skills": [],
    "preferred_skills": [],
    "responsibilities": [],
    "technologies": [],
    "job_domain": null,
    "education_requirements": [],
    "experience_min": null,
    "experience_max": null,
    "experience_requirement_type": "unspecified"
}
"""


# =========================================
# JOB INFORMATION EXTRACTION
# =========================================

def extract_job_information(
    title: str,
    description: str,
    requirements: str | None = None,
) -> JobExtractionResult:
    """
    Extract structured information from a job description.

    Args:
        title: Job title.
        description: Full job description.
        requirements: Additional recruiter-provided requirements.

    Returns:
        JobExtractionResult: Validated structured job information.

    Raises:
        RuntimeError: If extraction or response validation fails.
    """

    user_prompt = f"""
Extract structured information from the following job.

JOB TITLE:
{title}

JOB DESCRIPTION:
{description}

ADDITIONAL REQUIREMENTS:
{requirements or "Not provided"}

IMPORTANT INSTRUCTIONS:

- Extract individual skill names, not lengthy competency
  statements.
- Convert clearly identifiable technical competencies
  into their individual skill names.
- Keep required and preferred skills separate.
- Do not invent technologies or skills.
- Do not convert responsibilities into required skills
  unless their requirement status is explicitly established.
- Keep responsibilities as concise descriptive statements.
- Include all explicitly mentioned technologies.
- Extract experience requirements only when explicitly stated.
- Preserve whether experience is required, preferred,
  not_required, or unspecified.
- Distinguish explicitly fresher-friendly jobs from jobs
  that simply do not mention experience.
- Return valid JSON using the exact requested keys.
"""

    try:
        response = generate_response(
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
            temperature=0,
            max_completion_tokens=1500,
            response_format={
                "type": "json_object",
            },
        )

        result = JobExtractionResult.model_validate_json(response)

        logger.info(
            "Job information extraction completed successfully."
        )

        return result

    except ValidationError as exc:
        logger.exception("Invalid job extraction response.")

        raise RuntimeError(
            "Groq returned job information that failed validation."
        ) from exc

    except Exception as exc:
        logger.exception("Job information extraction failed.")

        raise RuntimeError(
            "Failed to extract structured job information."
        ) from exc
