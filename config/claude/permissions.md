# Permission Philosophy

This document explains the permission model for lib_n_utils. **Actual permissions are enforced in `~/.claude/settings.local.json` (global configuration, not replicated here).**

## Permission Hierarchy

**Global permissions** (`~/.claude/settings.local.json`) are the **source of truth**.

Project config cannot add or remove permissions. This ensures:
- Consistent security across all projects
- No permission conflicts
- Clear enforcement point

## Global Permission Model

### Always Allowed

```
Read
Write
Edit
Glob
Grep
WebFetch
WebSearch
Task
NotebookEdit
```

These tools are safe for file operations, search, and research.

### Allowed with Safety Restrictions

**Bash** - Allowed for specific command categories:

**Allowed:**
- `git *` - Full git operations
- `gh *` - GitHub CLI operations
- System utilities (ls, cat, find, etc.)
- Package managers

**Denied (Safety):**
- `rm`, `rm -rf` - Destructive file deletion
- `git reset --hard` - Destructive git operations
- `git push --delete` - Deleting remote branches

See `~/.claude/settings.local.json` for complete allow/deny list.

## Project-Specific Considerations

### lib_n_utils Utilities

Different utilities in `utils/` may have specific needs:

- **autoresearch** - Git, file operations, Python execution
- **lang_server** - Python/Node execution, port binding
- **reviewer** - File read/analyze, multi-language execution
- **cot** - HTML generation, file operations

All work within the global permission model above.

## Security Boundaries

### Package Installation

Package managers are allowed, but:
1. Always run `kluster_dependency_check` first (global CLAUDE.md)
2. Never auto-install without user approval
3. Check for security issues
4. Track in lock files

### Network Services

For utilities exposing network services:
- Document all network operations
- Require explicit user opt-in for startup
- Log external access attempts

## Contact and Questions

For permission issues:

1. Check `~/.claude/settings.local.json` (source of truth)
2. Review this document for rationale
3. See `CLAUDE.md` for related project rules

---

**Remember:** Permissions are global. This file documents philosophy only.

**Permission enforcement happens in:** `~/.claude/settings.local.json`
