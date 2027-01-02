---
paths:
  - "velbusaio/**"
  - ".agents/skills/velbus-ha-surface/**"
  - "tests/**"
---

# Velbus Home Assistant surface split

Ordinary bus messages may be Home Assistant entities; anything that writes module
memory (EEPROM) belongs on the config page only, never both.

Follow [.agents/skills/velbus-ha-surface/SKILL.md](../../.agents/skills/velbus-ha-surface/SKILL.md)
when adding or reviewing anything exposed to Home Assistant.
