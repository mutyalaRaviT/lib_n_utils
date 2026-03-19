# Getting Started with lib_n_utils

Welcome! This guide will help you install and use the autoresearch skill from lib_n_utils.

## Prerequisites

- **Claude Code** installed and running
- **Python 3.8+** installed (for autoresearch execution)
- **Git** installed (optional, for cloning and version control)

## Installation (Choose One)

### Option 1: Copy Skill to Global (Recommended for Most Users)

This makes the skill available everywhere.

```bash
# Navigate to lib_n_utils
cd /Users/ravim/Desktop/projects/lib_n_utils

# Copy autoresearch skill to global Claude Code
cp -r config/claude/skills/autoresearch ~/.claude/skills/

# Verify it's there
ls ~/.claude/skills/autoresearch/SKILL.md
```

**Now you can use it anywhere:**

```bash
cd ~/any-project
claude
/autoresearch plan
```

### Option 2: Symlink Skill (For Developers)

This creates a live link - changes here appear globally immediately.

```bash
# Navigate to lib_n_utils
cd /Users/ravim/Desktop/projects/lib_n_utils

# Create symlink
ln -s $(pwd)/config/claude/skills/autoresearch ~/.claude/skills/autoresearch

# Test it
claude
/autoresearch plan
```

**Pros:**
- Changes to skill files appear immediately
- Single source of truth
- Good for skill development

**Cons:**
- Only works if directory doesn't move
- Needs symlink support

### Option 3: Use Locally (No Installation)

Use the skill just in lib_n_utils, no global installation.

```bash
cd /Users/ravim/Desktop/projects/lib_n_utils
claude
/autoresearch plan
# Works! Found locally in config/claude/
```

## Verify Installation

```bash
# Start Claude Code
claude

# Type the command (it should work)
/autoresearch

# You should see the autoresearch skill menu
```

If you see "command not found", check:
1. Is ~/.claude/skills/autoresearch/ directory present?
2. Does ~/.claude/skills/autoresearch/SKILL.md exist?
3. Try restarting Claude Code

## Your First Autoresearch Run

### Step 1: Plan Your Goal

```bash
claude
/autoresearch plan
```

This will ask you to set up:
- **Goal** - What you want to improve (e.g., "Improve code quality in MyProject")
- **Metric** - How to measure success (e.g., "Test coverage >=80%")
- **Current Status** - Baseline (e.g., "Test coverage at 45%")
- **Constraints** - Any limitations

### Step 2: Run the Loop

```bash
/autoresearch
```

This runs the autonomous iteration loop, which will:
1. Analyze your code and goal
2. Identify improvements
3. Make changes
4. Test improvements
5. Report results
6. Repeat until goal is met or limit reached

### Step 3: Review Results

Autoresearch will show:
- What improvements were made
- Metrics before/after
- Confidence level
- What still needs work

## Common Commands

### Plan and Configuration

```bash
/autoresearch plan
# Set up goals, metrics, and constraints
# Answer interactive questions

/autoresearch security
# Plan a security audit instead
```

### Autonomous Workflows

```bash
/autoresearch debug
# Autonomous bug hunting

/autoresearch fix
# Find and fix errors

/autoresearch
# Main improvement loop
```

### Special Purposes

```bash
/autoresearch security
# STRIDE/OWASP security audit

/autoresearch ship
# Universal shipping workflow (code, docs, marketing)

/autoresearch scenario
# Generate use cases and scenarios

/autoresearch predict
# Multi-persona prediction
```

## Examples

### Example 1: Improve Code Quality

```bash
/autoresearch plan
# Goal: "Increase code quality in Python utilities"
# Metric: "SonarQube quality gate passes"
# Status: "Currently fails 5 rules"

/autoresearch
# Runs autonomous improvement loop
```

### Example 2: Security Audit

```bash
/autoresearch security
# Automatically runs STRIDE threat modeling
# OWASP Top 10 check
# Red team scenario generation
```

### Example 3: Ship a Release

```bash
/autoresearch ship
# Prepares code for release
# Generates changelog
# Creates shipping checklist
# Tests deployability
```

## Understanding the Workflow

### The Autoresearch Loop

```
1. Plan
   ↓
2. Understand (analyze code/goal)
   ↓
3. Generate (ideas for improvement)
   ↓
4. Implement (make changes)
   ↓
5. Verify (test improvements)
   ↓
6. Report (show results)
   ↓
   (Repeat until goal met)
```

### Autonomous Execution

Unlike normal Claude Code:
- Autoresearch runs **many iterations** without asking
- Uses your goal to guide decisions
- Makes changes autonomously
- Reports back with results

**Pro tip:** Set clear, measurable goals for better results.

## Troubleshooting

### Command Not Found

```bash
# Problem: /autoresearch command doesn't work

# Solution 1: Check installation
ls ~/.claude/skills/autoresearch/SKILL.md

# Solution 2: Restart Claude Code
# Close claude, then reopen it

# Solution 3: Check path in settings
# See ~/.claude/settings.json
```

### Skills Not Updating

```bash
# If you're using symlink and changes don't appear:
# Restart Claude Code
# Changes should appear immediately after restart
```

### Stuck in Loop

```bash
# If autoresearch seems to run forever:
# Press Ctrl+C to stop
# Set a clearer, more specific goal
# Try /autoresearch plan again
```

### Permission Denied

```bash
# If you see permission errors:
# Check global permissions in ~/.claude/settings.local.json
# Some operations may need explicit approval
# Always approve when asked
```

## Project-Local Usage

If you want to use skills just within lib_n_utils:

```bash
cd /Users/ravim/Desktop/projects/lib_n_utils
claude
/autoresearch  # Works! Found in ./config/claude/skills/
```

No global installation needed.

## Using Multiple Installations

You can have multiple installations:

1. **Global** copy in `~/.claude/skills/autoresearch/`
2. **Project-local** in `config/claude/skills/autoresearch/`
3. **Symlink** pointing to either

They can all coexist. Claude Code uses the first it finds in this order:
1. Project-local (config/claude/)
2. Global (~/.claude/)

## Next Steps

1. **Install** the skill using one of the methods above
2. **Try** `/autoresearch plan` to set a goal
3. **Run** `/autoresearch` to see autonomous improvement
4. **Explore** [config/claude/docs/examples/](examples/) for more examples
5. **Read** [config/claude/docs/agent-workflows.md](agent-workflows.md) to understand workflows

## Need Help?

- **Skill details:** See [config/claude/skills/autoresearch/SKILL.md](../skills/autoresearch/SKILL.md)
- **Workflows:** See [config/claude/docs/agent-workflows.md](agent-workflows.md)
- **Examples:** See [examples/autoresearch-examples.md](examples/autoresearch-examples.md)
- **Integration:** See [integration-guide.md](integration-guide.md)
- **Development:** See [skill-development.md](skill-development.md)

---

**Questions?** Check the relevant documentation or review [config/claude/memory.md](../memory.md) for known issues.

Happy autonomizing! 🤖
