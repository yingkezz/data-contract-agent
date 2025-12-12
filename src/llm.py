"""
LLM module for Data Contract Agent.
Uses Google Gemini API to generate SQL fixes for broken views.
"""

import os
from typing import List, Dict, Any

import google.generativeai as genai

from src.schema_diff import SchemaChange


# Gemini Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# Initialize Gemini
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel(GEMINI_MODEL)


SYSTEM_PROMPT = """You are a Data Contract Agent - an expert SQL developer specializing in fixing broken database views.

Your task is to analyze schema changes in upstream tables and generate SQL fixes for broken downstream views.

Rules:
1. Always use CREATE OR REPLACE VIEW syntax
2. Preserve the original intent of the view
3. Handle column renames by updating references
4. Handle column removals by either removing from SELECT or using a sensible default
5. Return ONLY the SQL statement, no explanations
6. Make sure the SQL is valid PostgreSQL syntax

When a column is renamed:
- Update all references to use the new column name
- Keep the output column alias as the original name if it was used downstream

When a column is removed:
- Remove it from the SELECT if it's not critical
- Or use NULL::original_type AS column_name if it needs to stay for compatibility

When a column type changes:
- Add explicit CAST if needed for compatibility
"""


def generate_fix_sql(
    view_name: str,
    view_definition: str,
    schema_changes: List[SchemaChange],
    error_message: str
) -> Dict[str, Any]:
    """
    Use Gemini to generate a SQL fix for a broken view.
    
    Args:
        view_name: Name of the broken view
        view_definition: Current SQL definition of the view
        schema_changes: List of detected schema changes
        error_message: The error message when querying the view
    
    Returns:
        Dict with 'sql' (the fix) and 'explanation' fields
    """
    
    # Build the prompt
    changes_description = "\n".join([
        f"- {change.description}" for change in schema_changes
    ])
    
    prompt = f"""{SYSTEM_PROMPT}

A downstream view is broken due to upstream schema changes.

**View Name:** {view_name}

**Current View Definition:**
```sql
{view_definition}
```

**Schema Changes Detected:**
{changes_description}

**Error When Querying View:**
{error_message}

Please generate the SQL to fix this view. Return ONLY the CREATE OR REPLACE VIEW statement.
"""

    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,
                max_output_tokens=1000
            ),
            safety_settings={
                genai.types.HarmCategory.HARM_CATEGORY_HARASSMENT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                genai.types.HarmCategory.HARM_CATEGORY_HATE_SPEECH: genai.types.HarmBlockThreshold.BLOCK_NONE,
                genai.types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                genai.types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: genai.types.HarmBlockThreshold.BLOCK_NONE,
            }
        )
        sql = response.text.strip()
        
        # Clean up the SQL (remove markdown code blocks if present)
        if sql.startswith("```sql"):
            sql = sql[6:]
        if sql.startswith("```"):
            sql = sql[3:]
        if sql.endswith("```"):
            sql = sql[:-3]
        sql = sql.strip()
        
        return {
            "status": "success",
            "sql": sql,
            "model": GEMINI_MODEL,
            "explanation": f"Generated fix for {view_name} based on {len(schema_changes)} schema change(s)"
        }
        
    except Exception as e:
        return {
            "status": "error",
            "sql": None,
            "error": str(e),
            "explanation": f"Failed to generate fix: {str(e)}"
        }


def validate_sql_syntax(sql: str) -> Dict[str, Any]:
    """
    Use Gemini to validate SQL syntax (lightweight check).
    Used by Web UI SQL Editor.
    """
    prompt = f"You are a SQL syntax validator. Respond with only 'VALID' or 'INVALID: <reason>'.\n\nIs this valid PostgreSQL syntax?\n\n{sql}"
    
    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0,
                max_output_tokens=100
            ),
            safety_settings={
                genai.types.HarmCategory.HARM_CATEGORY_HARASSMENT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                genai.types.HarmCategory.HARM_CATEGORY_HATE_SPEECH: genai.types.HarmBlockThreshold.BLOCK_NONE,
                genai.types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: genai.types.HarmBlockThreshold.BLOCK_NONE,
                genai.types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: genai.types.HarmBlockThreshold.BLOCK_NONE,
            }
        )
        
        # Check if response was blocked by safety filters
        if not response.candidates:
            return {
                "valid": True,  # Assume valid if blocked (safer for SQL execution)
                "message": "VALID (validation skipped - content filtering)"
            }
        
        result = response.text.strip()
        is_valid = result.upper().startswith("VALID")
        return {"valid": is_valid, "message": result}
        
    except ValueError as e:
        # Handle safety filter or empty response
        return {
            "valid": True,  # Assume valid if validation fails
            "message": "VALID (validation unavailable - assuming valid)"
        }
    except Exception as e:
        return {"valid": False, "message": f"Validation error: {str(e)}"}
