# lib_n_utils Project Memory

This document tracks the project's learnings, decisions, and insights.

## Active Context

### Current Focus Areas

- **v1.0 Release** - Establishing portable Claude Code skill library
- **Configuration System** - Three-tier hierarchy (global/project/utility)
- **Autoresearch Integration** - Imported v1.7.3 from utils/autoresearch/uditgoenka
- **GitHub Repository** - Setting up public skill library

### Known Issues and Workarounds

- (None documented yet - will be updated as encountered)

## Architectural Decisions

### Decision 1: Copy vs. Symlink Autoresearch Skill

**Decision:** COPY to config/claude/skills/

**Rationale:**
- Makes config/ self-contained and portable
- Users can grab just config/ and have full skill
- utils/ remains as "development source"
- Version tracking is explicit

### Decision 2: Three-Tier Configuration Hierarchy

**Decision:** Global → Project → Utility tiers with clear separation

**Rationale:**
- Global: Security and mandatory policies
- Project: Reusable patterns and portable skills
- Utility: Original implementations and development

### Decision 3: Project CLAUDE.md Is Additive Only

**Decision:** Project rules EXTEND global rules, never contradict

**Rationale:**
- Global rules (kluster) are mandatory
- Prevents configuration conflicts
- Clear communication of hierarchy

### Decision 4: Single Atomic Initial Commit

**Decision:** One comprehensive commit for clean git history

**Rationale:**
- Clean history for new repo
- All foundational structure in place at once
- Makes v1 release coherent

## Learnings Log

### 2026-03-19 - Initial Configuration System

**What worked well:**
- Three-tier hierarchy is intuitive and clear
- Separating concerns eliminates confusion
- Documenting philosophy prevents duplication
- Autoresearch skill requires no modifications

**Performance observations:**
- Config documentation is comprehensive
- Skills registry format scales for multiple skills

## Wastage to Address

### Potential Technical Debt

- **Placeholder Files** - Moved to archive/ with migration notes
- **Future v1.1** - Extract reviewer skill (currently empty)
- **Future v1.1** - Extract cot skill (19 HTML prototypes)
- **Future v1.1** - Create skill version-sync script

### Optimization Candidates

- **Symlink Option** - Script for developers
- **Skill Registry** - Could become queryable
- **Documentation** - Video walkthrough
- **CI/CD** - Automated skill tests

## Version Tracking

**Current Version:** v1.0.0

**Skills:**
- autoresearch: v1.7.3

**Future Skills (v1.1+):**
- reviewer, cot, netflix, lang_server

## Next Steps

### Immediate (v1.0)
1. Complete documentation files
2. Create GitHub repo
3. Initial commit and push
4. Verify skill installation

### Short Term (v1.1)
1. Extract reviewer skill
2. Extract cot skill
3. Add more examples

---

**Last Updated:** 2026-03-19
**Maintained By:** Claude Code autoresearch system
