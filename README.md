# lib_n_utils: Claude Code Skill Library

A curated collection of Claude Code skills, utilities, and configuration patterns for autonomous development workflows.

**Status:** v1.0.0 - Ready for use

## What's Inside

### 🤖 Autoresearch Skill (v1.7.3)

Autonomous goal-directed iteration system based on Karpathy's autoresearch principles.

- **8 commands** for different workflows (plan, debug, fix, security, ship, predict, scenario)
- **10 reference workflows** documenting each pattern
- **Works autonomously** with human-defined goals
- **Security focused** with STRIDE/OWASP audits

```bash
/autoresearch plan       # Set goals and metrics
/autoresearch debug      # Autonomous debugging
/autoresearch security   # Security audit
/autoresearch ship       # Ship code, docs, or anything
```

### 📚 Configuration Framework

Three-tier configuration system:
- **Global** (`~/.claude/`) - Security rules and mandatory policies
- **Project** (lib_n_utils/config/claude/) - Reusable patterns
- **Utility** (utils/*/) - Original implementations

Separates concerns and prevents configuration conflicts.

### 🛠️ Utilities

- **autoresearch** - Autonomous iteration (Karpathy pattern)
- **lang_server** - Multi-language REPL with Python, Haskell, Clojure, Elixir
- **cot** - Chain of Thought visualization (19 HTML prototypes)
- **reviewer** - Multi-language code review patterns
- **netflix** - Project organization and status dashboard

### 📖 Research & Projects

- **projects/** - Experimental research projects
- **research/** - Design experiments and references

## Quick Start

### 1. Install Autoresearch Globally

```bash
# Copy method (portable)
cp -r config/claude/skills/autoresearch ~/.claude/skills/

# Or symlink (development)
ln -s $(pwd)/config/claude/skills/autoresearch ~/.claude/skills/autoresearch
```

### 2. Use in Any Project

```bash
claude
/autoresearch plan
# Set goal, metric, baseline status
/autoresearch debug
# Autonomously hunt bugs
```

### 3. Or Use Project-Locally

```bash
cd lib_n_utils
claude
/autoresearch  # Discovered from config/claude/
```

## Structure

```
lib_n_utils/
├── config/claude/           ← Configuration system & skills
│   ├── README.md            ← Configuration overview
│   ├── skills/              ← Portable skill library
│   ├── docs/                ← Comprehensive guides
│   └── templates/           ← Reusable templates
│
├── utils/                   ← Utility implementations
│   ├── autoresearch/        ← Karpathy autoresearch
│   ├── lang_server/         ← Multi-language REPL
│   ├── cot/                 ← Chain of Thought tools
│   ├── reviewer/            ← Code review patterns
│   └── netflix/             ← Project organization
│
├── projects/                ← Research projects
├── research/                ← Design research
└── README.md                ← This file
```

## Documentation

### Getting Started
- [config/claude/README.md](config/claude/README.md) - Configuration system overview
- [config/claude/docs/getting-started.md](config/claude/docs/getting-started.md) - First-run guide
- [config/claude/docs/autoresearch-examples.md](config/claude/docs/examples/autoresearch-examples.md) - Practical examples

### For Developers
- [config/claude/CLAUDE.md](config/claude/CLAUDE.md) - Project conventions
- [config/claude/docs/skill-development.md](config/claude/docs/skill-development.md) - Creating skills
- [config/claude/docs/integration-guide.md](config/claude/docs/integration-guide.md) - Integration patterns

### For Understanding Concepts
- [config/claude/docs/agent-workflows.md](config/claude/docs/agent-workflows.md) - Autonomous agents
- [config/claude/memory.md](config/claude/memory.md) - Project learnings
- [config/claude/docs/common-workflows.md](config/claude/docs/examples/common-workflows.md) - Common patterns

## Available Skills

### autoresearch (v1.7.3)

**Autonomous goal-directed iteration**

Commands:
- `/autoresearch` - Main loop for iterative improvement
- `/autoresearch plan` - Configure goals and metrics
- `/autoresearch security` - Security audit (STRIDE + OWASP)
- `/autoresearch ship` - Universal shipping workflow
- `/autoresearch debug` - Autonomous debugging
- `/autoresearch fix` - Error crusher
- `/autoresearch scenario` - Use case generation
- `/autoresearch predict` - Multi-persona prediction

**Installation:**
```bash
# Copy to global
cp -r config/claude/skills/autoresearch ~/.claude/skills/

# Use project-locally
cd lib_n_utils && claude
/autoresearch plan
```

See [config/claude/skills/README.md](config/claude/skills/README.md) for details.

## Future Skills (v1.1+)

- **reviewer** - Multi-language code review patterns
- **cot** - Visualization and exploration tools
- **netflix** - Project organization and dashboards
- **lang_server** - Multi-language REPL skill wrapper

## Configuration Philosophy

### Three-Tier Hierarchy

**Global (~/.claude/)** → **Project (config/claude/)** → **Utility (utils/)**

- **Global:** Security rules, mandatory policies, cannot be overridden
- **Project:** Reusable patterns, portable skills, project conventions
- **Utility:** Original implementations, development sources

### No Duplication

Project config **extends, never contradicts** global rules:
- Global kluster.ai rules always apply
- Global permissions are source of truth
- Project adds conventions specific to lib_n_utils

## Installation Methods

### Method 1: Copy (Recommended for Users)

```bash
cp -r config/claude/skills/autoresearch ~/.claude/skills/
# Now available globally: /autoresearch
```

**Pros:** Portable, independent, stable
**Cons:** Manual updates needed

### Method 2: Symlink (Recommended for Developers)

```bash
ln -s $(pwd)/config/claude/skills/autoresearch ~/.claude/skills/autoresearch
# Changes reflected globally immediately
```

**Pros:** Live updates, single source of truth
**Cons:** Path-dependent

### Method 3: Project-Local (No Setup)

```bash
cd lib_n_utils
claude
/autoresearch  # Works automatically
```

**Pros:** No installation, project-portable
**Cons:** Only works in this project

## Development

### Project Memory
See [config/claude/memory.md](config/claude/memory.md) for:
- Architectural decisions
- Learnings and discoveries
- Known issues and workarounds
- Performance observations

### Contributing
To add new skills:
1. Create in utils/[skillname]/.claude/
2. Copy to config/claude/skills/[skillname]/
3. Update config/claude/skills/README.md
4. Create examples in docs/examples/
5. Test installation
6. Create PR

### Templates
- [Program template](config/claude/templates/program.md.template) - Karpathy-style
- [Skill template](config/claude/templates/skill.md.template) - Claude Code skills
- [Workflow template](config/claude/templates/workflow.md.template) - Reference workflows

## Version History

### v1.0.0 (Current)
- Initial release
- Complete autoresearch skill (v1.7.3)
- Comprehensive documentation
- Three-tier configuration system

### v1.1 (Planned)
- Additional skills (reviewer, cot)
- Skill version-sync script
- More examples

### v1.2+ (Future)
- Plugin marketplace submission
- Video documentation
- CI/CD integration

## Requirements

- **Claude Code** - Latest version
- **Python 3.8+** - For autoresearch and utilities
- **Git** - For version control (optional for skill use)

## License

MIT - See LICENSE file (to be added)

## Support

- **Getting Started:** [config/claude/docs/getting-started.md](config/claude/docs/getting-started.md)
- **Skill Usage:** [config/claude/skills/README.md](config/claude/skills/README.md)
- **Development:** [config/claude/docs/skill-development.md](config/claude/docs/skill-development.md)
- **Integration:** [config/claude/docs/integration-guide.md](config/claude/docs/integration-guide.md)
- **Questions:** [config/claude/memory.md](config/claude/memory.md#questions-for-future-consideration)

## Inspiration

- **Karpathy Autoresearch** - Original autonomous training loop pattern
- **Claude Code** - All tools and framework
- **Autonomous Development** - Multi-tool orchestration

## Next Steps

1. **Read** [config/claude/docs/getting-started.md](config/claude/docs/getting-started.md)
2. **Install** autoresearch skill
3. **Try** `/autoresearch plan` command
4. **Explore** [config/claude/docs/examples/](config/claude/docs/examples/)
5. **Share** feedback and improvements

---

**v1.0.0** | Updated 2026-03-19 | Ready for use and GitHub

Made with Claude Code for autonomous development workflows.
