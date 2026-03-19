# config/claude - Claude Code Configuration System

This directory contains the portable Claude Code configuration system for lib_n_utils, establishing best practices for autonomous development workflows, skills management, and multi-project integration.

## Overview

The configuration system is organized as a **three-tier hierarchy**:

```
Global (~/.claude/)          ← Security rules, mandatory policies, global plugins
    ↓ (extends, never contradicts)
Project (config/claude/)     ← Reusable patterns, portable skills, project context
    ↓ (uses patterns from)
Utility (utils/*/)           ← Individual tool implementations and development
```

## Quick Start

### Option 1: Use Skills Globally (Copy)

```bash
cp -r config/claude/skills/autoresearch ~/.claude/skills/
```

Then use `/autoresearch` commands in any Claude Code project.

### Option 2: Use Skills Globally (Symlink - Development Mode)

```bash
ln -s $(pwd)/config/claude/skills/autoresearch ~/.claude/skills/autoresearch
```

Changes to the skill here are immediately reflected globally.

### Option 3: Use Skills Project-Locally

Claude Code can discover skills in the local `.claude/` directory:

```bash
# In any project
/autoresearch  # Will find skills from local config/claude/
```

## Directory Structure

```
config/claude/
├── README.md                        ← You are here
├── CLAUDE.md                        ← Project-specific Claude Code instructions
├── settings.json                    ← Minimal project settings
├── permissions.md                   ← Permission philosophy (documentation)
├── memory.md                        ← Project learnings log
│
├── skills/                          ← Portable skill library
│   ├── README.md                    ← Skill registry and installation guide
│   └── autoresearch/                ← Autonomous goal-directed iteration skill
│       ├── SKILL.md                 ← Skill definition
│       └── references/              ← 10 workflow reference documents
│
├── commands/                        ← Command shortcuts
│   └── autoresearch/                ← 8 autoresearch subcommands
│
├── docs/                            ← Comprehensive documentation
│   ├── getting-started.md           ← First-run guide
│   ├── skill-development.md         ← How to create skills
│   ├── agent-workflows.md           ← Working with autonomous agents
│   ├── integration-guide.md         ← Integrating with global config
│   └── examples/                    ← Practical examples
│       ├── autoresearch-examples.md
│       └── common-workflows.md
│
├── templates/                       ← Reusable templates
│   ├── program.md.template          ← Karpathy-style program template
│   ├── skill.md.template            ← Claude Code skill template
│   └── workflow.md.template         ← Workflow reference template
│
└── archive/                         ← Historical files
    ├── update_agent_skill.md        ← Original placeholder
    └── migration-notes.md           ← What changed from v0
```

## Key Concepts

### Three-Tier Configuration Hierarchy

#### Tier 1: Global (~/.claude/)
**Source of truth for:**
- Security and mandatory policies (kluster.ai rules)
- Global permissions (what tools are allowed)
- Global plugins (frontend-design, rust-analyzer-lsp, etc.)
- Global hooks and integrations

**Never duplicated in project config.**

#### Tier 2: Project (lib_n_utils/config/claude/)
**Reusable patterns for:**
- Portable skill library (autoresearch, future skills)
- Project-specific conventions (code style, testing)
- Integration guides and examples
- Learnings and memory

**Always extends, never contradicts global rules.**

#### Tier 3: Utility (utils/*/.)
**Specific implementations:**
- Original skill source code (utils/autoresearch/uditgoenka/)
- Utility-specific documentation
- Development and testing

**Can be copied to config/ for distribution.**

### Configuration Precedence

```
Global CLAUDE.md (kluster rules)     ALWAYS applies
    ↓
Project CLAUDE.md (additive rules)   EXTENDS global
    ↓
Utility-specific rules               Used in context
```

**Critical principle:** Project config NEVER overrides global security rules.

## Available Skills

### autoresearch (v1.7.3)

Autonomous goal-directed iteration system with 8 commands:

- **`/autoresearch`** - Main loop for iterative improvement
- **`/autoresearch plan`** - Configure and plan automation
- **`/autoresearch security`** - STRIDE/OWASP security audit
- **`/autoresearch ship`** - Universal shipping workflow
- **`/autoresearch debug`** - Autonomous bug hunting
- **`/autoresearch fix`** - Error crusher workflow
- **`/autoresearch scenario`** - Use case generation
- **`/autoresearch predict`** - Multi-persona swarm prediction

See `skills/README.md` for installation and usage details.

## Configuration Hierarchy in Practice

### Global Rules Apply (Can't Override)

Global `~/.claude/CLAUDE.md` contains mandatory kluster.ai rules for:
- Automatic code review after every change
- Dependency validation before installation
- Chat session management
- Code verification summaries

**These are enforced globally and project config does not touch them.**

### Project Extends Rules

This project's `CLAUDE.md` adds:
- lib_n_utils-specific conventions
- Code style for Python/Clojure/Haskell/JavaScript
- Testing expectations
- References to global rules

**Never contradicts, only extends.**

### Permissions Document Philosophy

`permissions.md` documents the reasoning behind the allow/deny patterns in global `~/.claude/settings.local.json`. It does NOT contain permission definitions.

**Source of truth:** `~/.claude/settings.local.json` (global, not replicated here)

## Integration with Global Config

### Using Globally

1. **Copy skills to global:**
   ```bash
   cp -r config/claude/skills/autoresearch ~/.claude/skills/
   ```

2. **Or symlink for development:**
   ```bash
   ln -s $(pwd)/config/claude/skills/autoresearch ~/.claude/skills/autoresearch
   ```

3. **Use in any project:**
   ```bash
   claude  # Start Claude Code
   /autoresearch plan  # Works globally now
   ```

### Using Project-Locally

1. **Claude Code discovers local skills:**
   ```bash
   /autoresearch  # Finds skill in project config/claude/
   ```

2. **No installation needed, works immediately**

## Learnings and Memory

This project maintains an active memory log in `memory.md`:

- **Active Context** - What we're currently working on
- **Architectural Decisions** - Why choices were made
- **Learnings Log** - What worked and what didn't (by date)
- **Wastage to Address** - Cleanup and optimization candidates

See `memory.md` for the full log.

## Documentation

Complete guides available in `docs/`:

- **getting-started.md** - First-run guide and installation options
- **skill-development.md** - How to create new skills
- **agent-workflows.md** - Working with autonomous agents
- **integration-guide.md** - Integrating with global config
- **examples/** - Practical examples and common workflows

## Version Tracking

**Current Version:** v1.0.0

**Skills Included:**
- autoresearch: v1.7.3 (imported from utils/autoresearch/uditgoenka)

**Future Skills (v1.1+):**
- reviewer (multi-language code review patterns)
- cot (Chain of Thought visualization tools)
- netflix (project organization and architecture)

## Contributing

To add new skills or improve configuration:

1. Review `docs/skill-development.md`
2. Use `templates/skill.md.template` as starting point
3. Add to `skills/` directory
4. Update `skills/README.md` registry
5. Document in `docs/examples/`
6. Update root `README.md` version

## Next Steps

- Read `docs/getting-started.md` for detailed setup
- Try `/autoresearch plan` to see autonomous iteration
- Explore `skills/autoresearch/SKILL.md` for full documentation
- Check `docs/examples/` for practical workflows

## Support

- For skill questions: See `skills/README.md`
- For integration: See `docs/integration-guide.md`
- For development: See `docs/skill-development.md`
- For learnings: See `memory.md`

---

**Last Updated:** 2026-03-19
**Maintained as:** Portable Claude Code skill library
**Distribution:** Copy skills to ~/.claude/ or use project-locally
