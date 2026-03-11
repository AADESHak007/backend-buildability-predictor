import json
import google.generativeai as genai
from app.core.config import settings
from app.models.schemas import AIAnalysis, CompetitorApp


async def analyze_competitors(
    keyword: str,
    competitors: list[CompetitorApp],
) -> AIAnalysis:
    """
    Passes top competitor titles + descriptions to Gemini.
    """
    if not competitors:
        return AIAnalysis(
            keyword_targeted_indirectly=False,
            optimization_level="None",
            insight="No competitors found for this keyword.",
            recommended_title=f"{keyword.capitalize()} App",
            recommended_action="Proceed with development; market is wide open."
        )

    if not settings.gemini_api_key:
        return AIAnalysis(
            keyword_targeted_indirectly=False,
            optimization_level="None",
            insight="Gemini API key is missing. AI analysis skipped.",
            recommended_title=f"{keyword.capitalize()} App",
            recommended_action="Set GEMINI_API_KEY to enable AI insights."
        )

    genai.configure(api_key=settings.gemini_api_key)
    model = genai.GenerativeModel('gemini-3-flash-preview') # Latest model for analysis

    competitor_data = ""
    for comp in competitors:
        desc = comp.description[:300] if comp.description else "No description"
        competitor_data += f"App: {comp.name}\nDescription: {desc}\n---\n"

    system_prompt = (
        "You are a 'Market Gap Hunter' and ASO Analyst. Your mission is to automate Step 6 of our SOP: Naming Strategy."
        "\n\nSTRICT NAMING FORMULA: [Utility Word] + [Brand Keyword] + [Category Word]"
        "\nWorked Examples:"
        "\n- namelix -> Name Generator for Namelix Users"
        "\n- tinywow -> TinyWow Tools - PDF & Files"
        "\n- numbeo -> Numbeo City Match - Cost of Living"
        "\n- photopea -> Photo Editor for Photopea Files"
        "\n\nRules:"
        "\n1. Brand keyword MUST be in the title."
        "\n2. Add a utility word (Generator, Editor, Tracker, Converter)."
        "\n3. Keep under 30 characters."
        "\n4. Use a dash ( - ) or 'for' to separate."
        "\nRespond ONLY in JSON."
    )

    user_prompt = f"""
Keyword: {keyword}

Competitor list:
{competitor_data}

1. Analyze if the current top apps are 'Phonetic Matches' or 'Store Noise'.
2. Craft the 'Recommended Title' following the STRICT FORMULA above.

Return this JSON:
{{
  "keyword_targeted_indirectly": <bool>,
  "optimization_level": "None" | "Low" | "Medium" | "High",
  "insight": <2-3 sentences on market gap/noise>,
  "recommended_title": <formula-based title>,
  "recommended_action": <strategic next step>
}}
"""

    try:
        # Gemini usually doesn't have a specific system prompt parameter in simple generate_content calls
        # so we prepend it or use the chat interface if needed, but for prompt engineering, prepending is fine.
        response = await model.generate_content_async(
            f"{system_prompt}\n\n{user_prompt}",
            generation_config=genai.types.GenerationConfig(
                response_mime_type="application/json",
            )
        )
        
        text = response.text.strip()
        # Handle cases where the model might still output markdown fences even with response_mime_type
        if text.startswith("```json"):
            text = text[7:-3].strip()
        elif text.startswith("```"):
            text = text[3:-3].strip()
            
        data = json.loads(text)
        
        # If model returned a list, take the first item
        if isinstance(data, list) and len(data) > 0:
            data = data[0]
            
        return AIAnalysis(
            keyword_targeted_indirectly=data.get("keyword_targeted_indirectly", False),
            optimization_level=data.get("optimization_level", "None"),
            insight=data.get("insight", ""),
            recommended_title=data.get("recommended_title", ""),
            recommended_action=data.get("recommended_action", "")
        )

    except Exception as e:
        return AIAnalysis(
            keyword_targeted_indirectly=False,
            optimization_level="None",
            insight=f"AI analysis failed to parse or execute: {str(e)}",
            recommended_title=f"{keyword.capitalize()} App",
            recommended_action="Retry or check API key."
        )