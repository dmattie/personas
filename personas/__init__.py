"""Persona registry.

To add a new persona: copy an existing module in this package (e.g.
dana_bakery.py), edit PERSONA_ID / PERSONA_LABEL / PERSONA_PUBLIC /
PERSONA_SYSTEM_PROMPT, then add it to the imports and REGISTRY list below.
No changes to app.py are needed.
"""

from personas import cole_halifax, maya_northvan

_MODULES = [cole_halifax, maya_northvan]

# label -> {"id", "public", "system_prompt"}, in display order
REGISTRY = {
    m.PERSONA_LABEL: {
        "id": m.PERSONA_ID,
        "public": m.PERSONA_PUBLIC,
        "system_prompt": m.PERSONA_SYSTEM_PROMPT,
    }
    for m in _MODULES
}
