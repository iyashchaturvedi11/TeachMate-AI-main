"""Prompts for the visual teaching upgrade (single-call animated SVG).

A SINGLE LLM call should produce a self-contained animated SVG directly from
the teacher explanation + topic + visual_type + section title. No separate
storyboard round-trip: that was the cause of slow (10+ minute) generation.

There is also a static fallback prompt for when the animated call fails.
"""


# ---------------------------------------------------------------------------
# Single-call animated SVG (primary path)
# ---------------------------------------------------------------------------

def get_animated_visual_prompt(
    teacher_message: str,
    visual_type: str = "",
    concept: str = "",
    section_title: str = "",
) -> str:
    """Ask the LLM to produce ONE animated SVG that follows the explanation."""

    title_line = section_title.strip() or "the current section"
    visual_line = visual_type.strip() or "a relevant educational visual"
    concept_line = concept.strip() or "the current concept"

    return f"""You are an educational SVG illustrator for a live AI teacher.

Convert the teacher's explanation below into ONE self-contained, animated SVG
whiteboard that visually demonstrates what the teacher is saying.

SECTION: {title_line}
CORE CONCEPT: {concept_line}
VISUAL CONCEPT: {visual_line}

TEACHER EXPLANATION:
\"\"\"{teacher_message}\"\"\"

Break the explanation into 3-6 simple visual stages. Each stage is a rounded
rectangle showing a short label, with arrows connecting the stages in order.
The stages must follow the teacher's explanation step by step (for example:
person -> skin spot -> photo -> AI analysis -> risk -> earlier doctor visit).

DESIGN RULES:
- viewBox="0 0 800 500" width="800" height="500".
- Light background: #f8fafc.
- Title (short, from the explanation) centered at top, 16px, bold, dark.
- 3-6 stage boxes, each a rounded rectangle (rx=12):
  - a colored number circle (top-left)
  - a short centered label (14px, bold)
  - colored left border; use distinct colors per stage:
    #4F46E5, #7C3AED, #2563EB, #059669, #D97706
- Arrow lines (with arrowheads) connecting the stages in order.
- Keep it COMPACT. Use simple shapes and short labels only.
- Each stage group fades in sequentially with 2-second gaps:
  Stage 1: animation-delay: 0.5s
  Stage 2: animation-delay: 2.5s
  Stage 3: animation-delay: 4.5s
  Stage 4: animation-delay: 6.5s
  etc.

ANIMATION RULES:
- Use ONE CSS style block:
  @keyframes fadeIn {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: translateY(0); }} }}
  .fade-in {{ animation: fadeIn 0.6s ease forwards; opacity: 0; }}
- Title: class="fade-in" style="animation-delay: 0s"
- Each stage group: class="fade-in" style="animation-delay: Xs"
- Arrows: class="fade-in" style="animation-delay: (stage_delay - 0.3)s"

SAFE ELEMENTS ONLY:
svg, g, rect, circle, ellipse, line, path, polygon, polyline, text, style

STRICT RULES:
1. Output ONLY raw SVG. No markdown, no JSON, no explanation, no storyboard.
2. Self-contained: no external images, fonts, or URLs.
3. <style> allowed ONLY for CSS animation keyframes. No <script>.
4. Use sans-serif fonts (font-family="Arial, Helvetica, sans-serif").
5. Well-formed, starts with <svg xmlns="http://www.w3.org/2000/svg".
6. Do NOT use: script, foreignObject, iframe, image, a, form, external URLs,
   event handlers, javascript: URIs.

Return SVG only:"""


# ---------------------------------------------------------------------------
# Fallback — static diagram (original prompt, kept as safety net)
# ---------------------------------------------------------------------------

def get_visual_svg_prompt(
    visual_type: str,
    concept: str = "",
    section_title: str = "",
) -> str:
    """Build a prompt asking the LLM to emit a clean, safe, self-contained SVG."""

    concept_block = concept.strip() or "the concept being taught"
    title_block = section_title.strip() or "Concept diagram"

    return f"""You are creating an educational diagram for a student.

Given this visual specification, return ONLY a valid SVG.

SECTION TITLE: {title_block}
WHAT THE VISUAL SHOULD SHOW: {visual_type}
CORE CONCEPT: {concept_block}

The SVG should be:
- simple
- readable
- educational
- responsive
- visually structured
- appropriate for the lesson concept

Use only safe SVG elements:
svg
g
rect
circle
ellipse
line
path
polygon
polyline
text

STRICT RULES:
1. Output ONLY the raw SVG markup. No markdown fences, no explanations, no JSON.
2. The SVG must be self-contained: no external images, fonts, or URLs.
3. Root element MUST be:
   <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" width="800" height="500">
4. Use a readable sans-serif font family (e.g. font-family="Arial, Helvetica, sans-serif").
5. Use a simple, flat color palette with good contrast; rounded rects for boxes;
   clear arrows (line/path/polygon) between steps; short text labels.
6. Add a short title text near the top of the diagram.

Do NOT include:
script
style tags containing executable code
foreignObject
iframe
image
external URLs or href attributes
event handlers such as onclick=
JavaScript
HTML
forms
<a> links

Return SVG only:"""