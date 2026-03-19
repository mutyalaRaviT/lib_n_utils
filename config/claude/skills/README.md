# Skill Library

Available Claude Code skills for lib_n_utils and reuse across projects.

## Available Skills

### autoresearch (v1.7.3)

Autonomous goal-directed iteration based on Karpathy's autoresearch principles.

**Location:** `./autoresearch/SKILL.md`

**Commands:**
- `/autoresearch` - Main loop for iterative improvement
- `/autoresearch plan` - Configure automation and goals
- `/autoresearch security` - STRIDE/OWASP security audit with red team
- `/autoresearch ship` - Universal shipping workflow (code, content, marketing)
- `/autoresearch debug` - Autonomous bug hunting and fixing
- `/autoresearch fix` - Error crusher with fix validation
- `/autoresearch scenario` - Use case and scenario generation
- `/autoresearch predict` - Multi-persona swarm prediction

**Features:**
- 10 reference workflow documents
- 8 subcommands covering full development cycle
- Autonomous loop for hands-free iteration
- Security and quality focus

**Installation:**

#### Option 1: Global Installation (Copy)

```bash
cp -r autoresearch ~/.claude/skills/
# Now available globally: /autoresearch
```

#### Option 2: Global Installation (Symlink - Development)

```bash
ln -s $(pwd)/autoresearch ~/.claude/skills/autoresearch
# Changes here reflected globally immediately
```

#### Option 3: Project-Local (No Installation)

```bash
# In lib_n_utils or any project with config/claude/
/autoresearch  # Discovered automatically
```

**Quick Start:**

```bash
/autoresearch plan
# Follow prompts to set:
# - Goal (what you want to achieve)
# - Metric (how to measure success)
# - Initial status (baseline)

/autoresearch debug
# Hunts down and fixes issues

/autoresearch security
# Audits code for security problems
```

**Documentation:**
- Full skill definition: `autoresearch/SKILL.md`
- Workflows: `autoresearch/references/` (10 files)
- Examples: `../docs/examples/autoresearch-examples.md`
- Workflows: `../docs/agent-workflows.md`

**Source:** Originally from `utils/autoresearch/uditgoenka/`

---

## Future Skills (v1.1+)

### reviewer (Planned)

Multi-language code review patterns:
- Python code review
- Clojure/ClojureScript review
- Haskell code review
- Database schema review

**Status:** Empty templates in `utils/reviewer/` - ready for extraction

### cot (Planned)

Chain of Thought visualization and tools:
- Reasoning visualizers
- Decision tree explorers
- Multi-step planning visualizations

**Status:** 19 HTML prototypes in `utils/cot/` - ready for packaging

### netflix (Planned)

Project organization and visualization:
- Project status dashboard
- Progress tracking
- Resource allocation

**Status:** Prototype in `utils/netflix/` - ready for documentation

### lang_server (Planned)

Multi-language REPL and kernel server:
- Python kernel integration
- Haskell kernel support
- ClojureScript kernel
- Elixir kernel

**Status:** Working server in `utils/lang_server/` - needs skill wrapper

---

## Installation Methods

### Method 1: Copy (Recommended for Users)

```bash
cd lib_n_utils
cp -r config/claude/skills/autoresearch ~/.claude/skills/
```

**Pros:**
- Portable (works on different machines)
- Independent (no path dependencies)
- Stable (versions don't change automatically)

**Cons:**
- Updates require manual re-copy

### Method 2: Symlink (Recommended for Developers)

```bash
cd lib_n_utils
ln -s $(pwd)/config/claude/skills/autoresearch ~/.claude/skills/autoresearch
```

**Pros:**
- Live updates (changes here reflect globally)
- Single source of truth
- Easy development workflow

**Cons:**
- Path-dependent (breaks if directory moves)
- Requires symlink support (not on all systems)

### Method 3: Project-Local (No Setup)

```bash
# In any project with config/claude/
/autoresearch  # Works automatically
```

**Pros:**
- No global installation needed
- Project-portable
- Version control friendly

**Cons:**
- Only works in this project
- Other projects need their own copy

---

## Using Skills

### In lib_n_utils

```bash
cd /Users/ravim/Desktop/projects/lib_n_utils
claude
/autoresearch plan
```

Skills discovered from local `config/claude/skills/`.

### Globally (After Installation)

```bash
cd ~/any-project
claude
/autoresearch plan
```

Skills discovered from `~/.claude/skills/`.

---

## Skill Development

### Adding New Skills

1. Create `skills/[skillname]/SKILL.md` using template
2. Add to `skills/README.md` registry
3. Create documentation in `../docs/`
4. Test installation and usage
5. Update root `README.md` version

### Skill Template

See `../templates/skill.md.template` for structure.

### Version Tracking

Each skill includes version in SKILL.md:
- Major.Minor.Patch format
- Update when adding/changing commands
- Document breaking changes

---

## Maintenance

### Keeping Skills in Sync

Current manual process:
1. Update skill in `utils/[skillname]/.claude/`
2. Copy changes to `config/claude/skills/[skillname]/`
3. Update version in `skills/README.md`
4. Commit changes
5. Push to GitHub

**Future (v1.2):** Automated sync script

### Testing Skills

```bash
# Copy to ~/.claude/
cp -r autoresearch ~/.claude/skills/

# Test in Claude Code
claude
/autoresearch plan
/autoresearch debug
# ... test each command
```

### Reporting Issues

For skill bugs:
1. Try with current copy from `config/claude/skills/`
2. Check `memory.md` for known issues
3. Update issue if found, or create new issue

---

## Versioning

**Skills Registry Version:** 1.0.0

**Skills:**
- autoresearch: v1.7.3
- (others: planned)

**Registry Updates:**
- Update this file when skills change
- Document version changes
- Maintain backwards compatibility when possible

---

## Questions?

- **How to install:** See "Installation Methods" above
- **How to use:** See skill SKILL.md or `../docs/getting-started.md`
- **How to create skills:** See `../docs/skill-development.md`
- **Integration questions:** See `../docs/integration-guide.md`

---

**Last Updated:** 2026-03-19
**Maintained As:** Portable skill library for lib_n_utils
