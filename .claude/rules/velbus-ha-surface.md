---
paths:
  - "velbusaio/**"
  - "skills/velbus-ha-surface/**"
  - "tests/**"
---

# Velbus Home Assistant surface split

Ordinary bus messages may be Home Assistant entities; anything that writes module
memory (EEPROM) belongs on the config page only, never both.

Follow [skills/velbus-ha-surface/SKILL.md](../../skills/velbus-ha-surface/SKILL.md)
when adding or reviewing anything exposed to Home Assistant.
