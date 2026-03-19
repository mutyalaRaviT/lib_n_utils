# lib_n_utils v1 Cleanup & Enhancement Plan

**Status:** v1.0.0 Released | Planning cleanup and path to v1.1+

## Current State (v1.0.0)

✅ **Complete:**
- Three-tier configuration system (Global/Project/Utility)
- Autoresearch skill v1.7.3 fully imported and documented
- Comprehensive config/claude documentation
- Getting started guide
- GitHub repository public and ready
- Single atomic initial commit
- 129 files, ~35K lines committed

**Working Well:**
- Skill installation (copy/symlink methods)
- Project-local skill discovery
- Documentation organization
- Portable configuration patterns

## Cleanup Phase 1: Documentation Completion (v1.0.1)

**Priority:** High - Improve usability without breaking changes

### Files to Complete

**Empty Documentation Files (v1.0 stubs):**
1. `config/claude/docs/skill-development.md` - Add comprehensive guide
2. `config/claude/docs/agent-workflows.md` - Add workflow patterns
3. `config/claude/docs/integration-guide.md` - Add integration examples
4. `config/claude/docs/examples/autoresearch-examples.md` - Real-world examples
5. `config/claude/docs/examples/common-workflows.md` - Common patterns
6. `config/claude/templates/*.template` - Complete all 3 templates

**Missing but Important:**
- LICENSE file (MIT recommended)
- CONTRIBUTING.md guide
- Skill installation script (install.sh)
- Quick reference card

### Deletion Candidates

**Remove redundant/old files:**
- `config/claude/claude_md_dev.md` - Replaced by config/claude/CLAUDE.md
- `config/claude/skills.md` - Replaced by skills/README.md
- `config/claude/training/` - Training directory (placeholder structure)
- Empty placeholder references

### Cleanup Actions

```bash
# Remove duplicates
rm config/claude/claude_md_dev.md
rm config/claude/skills.md
rm -rf config/claude/training/

# Add MIT license
curl https://opensource.org/licenses/MIT > LICENSE

# Create CONTRIBUTING.md
# Create install.sh script
```

## Cleanup Phase 2: Code Quality Review (v1.0.2)

**Priority:** Medium - Improve consistency and maintainability

### Code Review Checklist

**Documentation Quality:**
- [ ] All markdown files are consistent formatting
- [ ] All code examples run (tested)
- [ ] All links are valid (no 404s)
- [ ] No hardcoded paths (use relative paths)
- [ ] Consistent terminology

**Configuration Quality:**
- [ ] No duplicate settings between global and project
- [ ] Permissions documentation matches actual settings
- [ ] No secrets or credentials exposed
- [ ] All JSON files valid

**Git Quality:**
- [ ] No large binary files in git
- [ ] .gitignore covers all standard ignores
- [ ] Embedded git repos resolved (submodules or removed)
- [ ] Commit history clean and meaningful

### Fixes to Make

1. **Resolve embedded git repositories**
   ```bash
   # Currently: utils/autoresearch/karpathy and uditgoenka are git repos
   # Solution: Convert to submodules OR remove .git folders
   git rm --cached utils/autoresearch/karpathy
   # Either: git submodule add <url> or rm -rf .git in subdir
   ```

2. **Verify all symlink examples**
   - Test symlink installation instructions
   - Ensure paths are relative
   - Add troubleshooting for path issues

3. **Validate permission documentation**
   - Cross-reference with global ~/.claude/settings.local.json
   - Test all mentioned allow/deny patterns
   - Document any discrepancies

4. **Test skill installation**
   - Copy to ~/.claude/skills/
   - Run each /autoresearch command
   - Verify all 8 subcommands work
   - Test in different project contexts

## Cleanup Phase 3: Structural Refinement (v1.1)

**Priority:** Medium - Optimize organization for scale

### Unnecessary Directories to Assess

**Keep or Remove?**

1. **projects/** directory
   - Decision: Keep for now (shows experimental work)
   - Action: Create projects/README.md explaining purpose
   - Future: May split to separate repo

2. **research/** directory
   - Decision: Keep for now (supports lib_n_utils philosophy)
   - Action: Create research/README.md with index
   - Future: May split to separate repo

3. **utils/lang_server/** - Large number of notebooks
   - Decision: Keep but document
   - Action: Add utils/lang_server/README.md
   - Consider: Move heavy notebooks to separate artifact store

### File Organization

**Current:**
```
utils/
├── autoresearch/        (2 implementations)
├── cot/                 (19 HTML + doc)
├── lang_server/         (Flask API + 30+ notebooks)
├── reviewer/            (empty structure)
└── netflix/             (2 docs)
```

**Improvement:** Add README to each utils/* explaining:
- Purpose
- What's inside
- How to use
- Status (active/archived/planned)
- Future plans

### Add Missing READMEs

```bash
# utils/autoresearch/README.md
# utils/cot/README.md
# utils/lang_server/README.md
# utils/reviewer/README.md
# utils/netflix/README.md
# projects/README.md
# research/README.md
```

## Cleanup Phase 4: Extraction & Distribution (v1.1+)

**Priority:** Low to Medium - Expand skill library

### Skills Ready for Extraction

1. **reviewer** (Code review patterns)
   - Status: Empty structure in utils/reviewer/
   - Action: Add multi-language review patterns
   - Timeline: v1.1
   - Effort: 2-3 days

2. **cot** (Chain of Thought tools)
   - Status: 19 HTML prototypes exist
   - Action: Package as interactive skill
   - Timeline: v1.1
   - Effort: 3-5 days

3. **netflix** (Project organization)
   - Status: 2 design docs in utils/netflix/
   - Action: Create full skill + UI
   - Timeline: v1.2
   - Effort: 5-7 days

4. **lang_server** (REPL skill wrapper)
   - Status: Working Python API exists
   - Action: Wrap as Claude Code skill
   - Timeline: v1.2
   - Effort: 3-4 days

### Extraction Process

For each skill:

```bash
# 1. Create skill definition
cp templates/skill.md.template config/claude/skills/[name]/SKILL.md

# 2. Extract source from utils/
cp -r utils/[name] config/claude/skills/[name]/

# 3. Document in registry
# Update config/claude/skills/README.md

# 4. Create examples
# Create docs/examples/[name]-examples.md

# 5. Test installation
cp -r config/claude/skills/[name] ~/.claude/skills/
# Test /[name] command

# 6. Commit
git add config/claude/skills/[name]
git add docs/examples/[name]-examples.md
git commit -m "Add [name] skill v1.0.0"
```

## Cleanup Phase 5: Automation & Tooling (v1.2+)

**Priority:** Low - Nice to have, improves developer experience

### Scripts to Create

1. **install.sh** - Automated skill installation
   ```bash
   #!/bin/bash
   cp -r config/claude/skills/autoresearch ~/.claude/skills/
   cp -r config/claude/skills/cot ~/.claude/skills/
   # ... etc
   echo "Skills installed to ~/.claude/skills/"
   ```

2. **test.sh** - Test all skills
   ```bash
   # Verify skill installation
   # Test each command
   # Run examples
   ```

3. **sync-skills.sh** - Sync from utils/ to config/claude/
   ```bash
   # Automated version checking
   # Auto-copy on updates
   # Update registry
   ```

4. **validate.sh** - Validate configuration
   ```bash
   # Check for duplicates
   # Validate JSON
   # Test symlinks
   # Verify permissions
   ```

### CI/CD Pipeline (v1.2+)

GitHub Actions workflow:
- Lint markdown
- Validate JSON config
- Test skill installation
- Run examples
- Check for security issues
- Deploy to docs site

## Version Roadmap

### v1.0.0 (Current) ✅
- Autoresearch skill complete
- Configuration system established
- GitHub repository live
- Documentation foundation
- 129 files, ~35K lines

### v1.0.1 (Next - Documentation)
- Complete stub documentation
- Remove redundant files
- Add LICENSE
- Add CONTRIBUTING.md
- Test all examples
- **Timeline:** 1-2 weeks

### v1.0.2 (Code Quality)
- Resolve embedded git repos
- Test all installations
- Validate permissions
- Clean up structure
- **Timeline:** 1 week

### v1.1 (Multiple Skills)
- Add reviewer skill
- Add cot skill
- Version-sync script
- Enhanced examples
- **Timeline:** 3-4 weeks
- **New Files:** ~2K lines

### v1.2 (Automation & Tools)
- Installation scripts
- Testing framework
- CI/CD pipeline
- Video documentation
- **Timeline:** 4-5 weeks
- **New Files:** ~1K lines (scripts)

### v2.0 (Plugin System)
- Convert to Claude Code plugins
- Marketplace submission
- Automated versioning
- Skill dependency system
- **Timeline:** 2-3 months

## Key Cleanup Priorities

**Must Do (Blocking):**
1. ✅ Resolve embedded git repos (submodules or removal)
2. ✅ Test skill installation works end-to-end
3. ✅ Verify no credentials/secrets exposed
4. ✅ Validate all documentation links

**Should Do (Improves Quality):**
1. Complete empty documentation files
2. Add LICENSE and CONTRIBUTING.md
3. Remove redundant placeholder files
4. Add README to each utils/* directory

**Nice To Have (Future Phases):**
1. Installation scripts
2. Automated testing
3. CI/CD pipeline
4. Video documentation

## Metrics for v1 Success

**Documentation:**
- [ ] 100% of features documented
- [ ] All examples tested and working
- [ ] No broken links
- [ ] Getting started < 15 minutes

**Code Quality:**
- [ ] Zero duplicates (global vs project)
- [ ] All permissions documented
- [ ] All JSON files valid
- [ ] Clean git history

**Usability:**
- [ ] Skill installs in < 2 minutes
- [ ] All 8 autoresearch commands work
- [ ] Works globally AND project-locally
- [ ] Cross-platform compatible

**Maintainability:**
- [ ] Clear upgrade path to v1.1+
- [ ] Extraction process documented
- [ ] New skills can be added easily
- [ ] Submodule strategy clear

## Questions for Planning Next Phase

1. Should projects/ and research/ be separate repos?
2. Should we support more languages (Go, Rust, Swift)?
3. Should we create a skill marketplace registry?
4. Should skill versions be auto-synced from utils/?
5. Should we add a CLI for skill management?

## Timeline Summary

```
v1.0.1 (Docs)      ├─ 1-2 weeks
v1.0.2 (Quality)   ├─ 1 week
v1.1 (Skills)      ├─ 3-4 weeks
v1.2 (Tools)       ├─ 4-5 weeks
v2.0 (Plugins)     └─ 2-3 months (future)
```

**Total to v1.1:** ~5-7 weeks of part-time work

## Next Immediate Actions

1. **This Week:**
   - [ ] Complete documentation files
   - [ ] Remove redundant files
   - [ ] Add LICENSE file
   - [ ] Test skill installation

2. **Next Week:**
   - [ ] Resolve git submodule issues
   - [ ] Add READMEs to all directories
   - [ ] Test all permissions
   - [ ] Create CONTRIBUTING.md

3. **Within 2 Weeks:**
   - [ ] v1.0.1 release with completed docs
   - [ ] Update project memory.md
   - [ ] Plan v1.1 skill extraction

---

**Prepared:** 2026-03-19
**For:** lib_n_utils v1.0.0 release
**Status:** Ready for execution
**Effort Estimate:** 5-7 weeks to v1.1
**Filename:** lib_n_utils_v1.0.1_plan.md
**Location:** Root of lib_n_utils project
