# lib_n_utils Project Instructions for Claude Code

This file defines project-specific Claude Code instructions for lib_n_utils. It **complements, not replaces** the global instructions in `~/.claude/CLAUDE.md`.

## Global Rules Still Apply

**IMPORTANT:** The global `~/.claude/CLAUDE.md` contains mandatory kluster.ai code verification rules that apply to this project:

- Automatic code review (`kluster_code_review_auto`) after every file change
- Dependency validation (`kluster_dependency_check`) before package installation
- Manual code review on request (`kluster_code_review_manual`)
- Chat session management with kluster summaries
- End-of-turn verification summaries

See `~/.claude/CLAUDE.md` for complete details. These rules are **not duplicated here** to avoid sync issues.

## Project-Specific Conventions

### Project Structure

```
lib_n_utils/
├── config/claude/              ← Configuration system (this directory)
├── utils/                      ← Utility implementations and skills
│   ├── autoresearch/          ← Autonomous iteration (Karpathy pattern)
│   ├── cot/                   ← Chain of Thought UI prototypes
│   ├── lang_server/           ← Multi-language REPL server
│   ├── reviewer/              ← Code review patterns (multi-lang)
│   └── netflix/               ← Project organization tool
├── projects/                  ← Research and experimental projects
├── research/                  ← Design research materials
└── README.md                  ← Project overview
```

**Key Principle:** Utilities in `utils/` are the source implementations. Skills are copied to `config/claude/` for distribution.

### Code Style and Conventions

**Python** (utils/autoresearch/*, utils/lang_server/)
- PEP 8 compliant
- Type hints for public APIs
- Docstrings for functions and classes
- 4-space indentation
- Black formatting (if applicable)

**ClojureScript/Clojure** (utils/lang_server, utils/cot)
- Follow Clojure conventions from clojure-style-guide
- Proper namespace organization
- Use existing utility patterns in the codebase
- Test with cljs.test

**Haskell** (utils/lang_server kernels)
- Haskell2010 or GHC standard
- Clear type signatures
- Functional style preferred
- Comment non-obvious logic

**JavaScript/HTML** (utils/cot, utils/netflix)
- React patterns for UI components
- Semantic HTML
- Clear separation of concerns
- Document interactive behaviors

### Testing Expectations

**Unit Tests:** Required for new utilities
- Python: pytest
- Clojure: cljs.test
- JavaScript: jest (if applicable)
- Haskell: QuickCheck (if applicable)

**Integration Tests:** For skills and tools
- Test skill commands work correctly
- Verify multi-language compatibility
- Test with real data

**No Testing Bypass:** Even "simple" changes should have test coverage if modifying code paths.

### Skill Development

When creating new skills:

1. Use template: `config/claude/templates/skill.md.template`
2. Follow autoresearch v1.7.3 structure (see `skills/autoresearch/SKILL.md`)
3. Document in `config/claude/docs/skill-development.md`
4. Add examples to `config/claude/docs/examples/`
5. Register in `config/claude/skills/README.md`

### Documentation

**Required Documentation:**
- All skills must have complete SKILL.md
- All public utilities must have README.md
- Integration guides for multi-language tools
- Workflow examples for complex skills

**Documentation Style:**
- Clear, action-oriented language
- Code examples for every feature
- Cross-references to related docs
- Version tracking

## Configuration Hierarchy for this Project

### Tier 1: Global (~/.claude/)

**Not touched by project config. Contains:**
- kluster.ai mandatory rules (CLAUDE.md)
- Global permissions (settings.local.json)
- Global plugins: frontend-design, rust-analyzer-lsp
- Global hooks for kluster integration

### Tier 2: This Project (config/claude/)

**Reusable patterns for lib_n_utils:**
- Portable skill library (skills/autoresearch, future skills)
- Project-specific code style and conventions
- Integration guides and examples
- Project learnings (memory.md)

### Tier 3: Utilities (utils/*/)

**Specific implementations:**
- Original tool source (utils/autoresearch/uditgoenka)
- Utility READMEs and documentation
- Development and testing harnesses

### Key Rules

1. **Global rules always apply** - Project cannot override kluster rules or global permissions
2. **Project extends, never contradicts** - New conventions must align with global rules
3. **Skills are portable** - Can be copied to ~/.claude/ or used project-locally
4. **Utilities are development sources** - Keep original tools in utils/, distribute via config/

## Tool Selection and Defaults

### Recommended Tools

**For Code Generation:**
- Use dedicated tools: Read, Write, Edit, Glob, Grep
- Avoid Bash for file operations
- Use Bash for git, system operations, and command execution

**For Exploration:**
- Use Glob for file pattern matching
- Use Grep for content search
- Use Task with Explore agent for complex searches

**For Planning Complex Tasks:**
- Use EnterPlanMode for multi-step implementations
- Use Task with Plan agent for architectural decisions
- Document decisions in memory.md

### Git Workflow

**Commits for this project should:**
- Be atomic (one logical change per commit)
- Have descriptive messages
- Include co-author if AI-generated
- Never include large generated files

**Avoid:**
- Force pushes (use caution, only with user approval)
- Destructive operations without confirmation
- Secrets or credentials in commits

## Performance and Optimization

### Making Claude Code Faster

1. **Model Selection:**
   - Use Haiku for quick fixes and explorations (default)
   - Use Sonnet for complex reasoning and architectural work
   - Use Opus only when necessary (research, large refactors)

2. **Tool Usage:**
   - Batch independent tool calls (parallel execution)
   - Avoid redundant searches (cache results in messages)
   - Use Glob/Grep instead of Bash find/grep

3. **Context Management:**
   - Keep memory.md updated (summary of learnings)
   - Reference plan files instead of re-explaining context
   - Use Task agents for delegation instead of doing everything

### Skills for Performance

- **autoresearch**: Autonomous iteration reduces manual debugging
- **skills/**: Reusable skills eliminate repetitive explanations
- **config/claude/docs/**: Documentation reduces Q&A back-and-forth

## Memory Management

This project uses `memory.md` to track learnings:

**Active Context** - What we're currently working on
- Current focus areas
- Known issues and workarounds

**Architectural Decisions** - Permanent choices made
- Why certain patterns were chosen
- Trade-offs accepted
- Alternative approaches rejected

**Learnings Log** - Discoveries by date
- What worked well
- What didn't work
- Performance optimizations
- Integration gotchas

**Wastage to Address** - Cleanup candidates
- Technical debt items
- Inefficiencies found
- Optimization opportunities
- Files to consolidate

See `memory.md` for the full log.

## Troubleshooting

### Skill Not Found

```bash
# Ensure autoresearch is installed
ls ~/.claude/skills/autoresearch/SKILL.md

# Or use project-locally
claude  # In lib_n_utils directory
/autoresearch  # Should work
```

### Permission Denied

Refer to `permissions.md` and global `~/.claude/settings.local.json`:
- Read, Write, Edit, Glob, Grep are always allowed
- Bash is allowed with specific command restrictions
- Destructive operations (rm, git reset --hard) require approval

### Kluster Issues

See global `~/.claude/CLAUDE.md` for kluster troubleshooting:
- Chat ID management across sessions
- Trial expiration handling
- Clarification requests

## Integration Examples

### Using Autoresearch for Code Improvement

```bash
cd /Users/ravim/Desktop/projects/lib_n_utils
claude
/autoresearch plan  # Set up goals and metrics
/autoresearch debug  # Hunt down bugs
/autoresearch fix  # Apply fixes
/autoresearch security  # Audit for issues
```

### Using Global Config

```bash
# Skills available globally after installation
/autoresearch
/autoresearch plan
/autoresearch security
/autoresearch ship

# Applies to any project with global installation
```

### Cross-Project Skills

Copy skills to ~/.claude/ to use across multiple projects:

```bash
cp -r config/claude/skills/autoresearch ~/.claude/skills/

# Now available in any project
cd ~/another-project
/autoresearch  # Works here too
```

## Version and Maintenance

**Current Version:** v1.0.0
**Last Updated:** 2026-03-19
**Maintenance:** Regular updates to memory.md, documentation in docs/

**When to Update This File:**
- New project conventions
- Code style changes
- Skill development guidelines
- Troubleshooting solutions

**When NOT to Update This File:**
- Global rule changes (update global CLAUDE.md instead)
- Temporary workarounds (update memory.md instead)
- Skill-specific docs (update docs/skill-development.md instead)

## Questions or Issues?

- For skill usage: See `skills/README.md` and `skills/autoresearch/SKILL.md`
- For integration: See `docs/integration-guide.md`
- For development: See `docs/skill-development.md`
- For project learnings: See `memory.md`

---

**This project is designed as a reusable Claude Code skill library.**

Skills can be installed globally or used project-locally. All configurations respect the global security rules while providing project-specific patterns for autonomous development workflows.
