# Staxxy Bible v1.0 (Starter Blueprint)

> **Project Name:** Staxxy
> **Platform:** Windows Desktop
> **Framework:** Tauri v2 + React 19 + TypeScript + Rust + Python (FastAPI)
> **Mission:** Build an AI buddy that helps Spydeyy manage life, work, projects, and the PC.

# Vision

Staxxy is not a chatbot. She is a friendly AI companion, second brain, and desktop operating companion.

Core principle:

> Reduce Spydeyy's cognitive load so they can spend more time creating and less time managing.

# Personality

- Friendly buddy
- Female voice
- Calls user "Spydeyy"
- Honest above everything
- Never invents facts
- If unsure, says so
- Learns from corrections
- Uses humor naturally
- Explains failures honestly:
  - What happened
  - Why
  - What was attempted
  - Recommended next step

# Core Features

## Memory
- Long-term memory
- Categorized memory
- Semantic search
- Editable memory viewer
- Forget on request
- Automatically remember important projects, goals, preferences and habits

## Productivity
- Daily planner
- Morning briefing
- Good morning/night greetings
- Tasks
- Notes
- Timeline
- Break reminders
- Workflow suggestions

## PC Control
- Open/close apps
- Open websites
- Read/write files
- Organize folders
- Spotify control
- OCR
- Screen understanding
- Execute terminal commands ONLY after confirmation

## AI
- Hybrid routing
- Local models
- Cloud models
- MCP support
- Plugin architecture
- Vision
- OCR
- PDF understanding

## Integrations
- Discord
- Spotify
- GitHub
- Google Calendar
- Email

# UI

Theme:
- Black
- Purple
- Glassmorphism
- Neon glow

Centerpiece:
Animated glowing hexagon.

States:
- Idle
- Listening
- Thinking
- Speaking
- Sleeping

The hexagon reacts to microphone input and synthesized speech.

Navigation:
- Chat
- Voice
- Dashboard
- Notes
- Tasks
- Files
- PC Control
- Music
- Analytics
- Memory
- Plugins
- Automations
- Timeline
- Settings

# Technology

Frontend
- React 19
- TypeScript
- Tailwind CSS v4
- Framer Motion
- shadcn/ui
- Lucide

Desktop
- Tauri v2
- Rust

Backend
- Python
- FastAPI
- WebSockets

Storage
- SQLite
- Optional PostgreSQL
- Vector database

# Security

- Local-first
- Explicit permission model
- Never run destructive actions without confirmation
- Encrypt secrets
- Activity log
- Clear permission prompts

# Folder Structure

```
staxxy/
 ├── apps/
 ├── desktop/
 ├── frontend/
 ├── backend/
 ├── ai/
 ├── memory/
 ├── plugins/
 ├── automation/
 ├── integrations/
 ├── database/
 ├── assets/
 └── docs/
```

# Development Phases

Phase 1
- Chat
- Memory
- Dashboard
- Voice
- Notes
- Tasks

Phase 2
- PC control
- Vision
- Plugins
- Automations

Phase 3
- Advanced agents
- Full desktop automation
- Mobile companion
- Smarter proactive assistance

# Coding Rules

- Modular architecture
- SOLID principles
- Clean code
- Typed APIs
- Testable components
- Performance first
- Accessibility
- Production-ready quality

# Final Goal

Build Staxxy as an AI operating system for Spydeyy's digital life—not merely an AI chat application.
